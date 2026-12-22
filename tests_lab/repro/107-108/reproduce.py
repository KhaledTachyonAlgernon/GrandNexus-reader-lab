"""Reproduce the three retired runs from immutable evidence, offline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
RUNS = ("107-initial", "107-replication", "108")
SEALS = {
    "107-initial": "14e403010df341583b045d937d0c96ca802643d91e3479347626c95ccce908d3",
    "107-replication": "8542bfa30678752c8204bae09f77449e333f9f13abe816d09a5bbec8c61ee61b",
    "108": "6c701a576339b8de081046e390860186114eb3286ce4f159038ac7a7d6b37b74",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_files():
    for line in (ROOT / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        expected, name = line.split("  ", 1)
        check(sha((ROOT / name).read_bytes()) == expected, f"SHA-256 mismatch: {name}")


def lines(data):
    return [json.loads(row) for row in data.splitlines()]


def read_json(path):
    return json.loads(path.read_bytes())


def inputs(run):
    folder = ROOT / run
    payload = (folder / "B.jsonl").read_bytes()
    if run == "108":
        import evaluate335 as e
        lessons = (folder / "A.jsonl").read_bytes()
        key = (folder / "key.jsonl").read_bytes()
        check(e.seal(lessons, key) == SEALS[run], "joint A/B seal")
        rows = e.jsonlines(key, 48)
        e.preflight(e.jsonlines(lessons, 24), rows)
        check(payload == e.stdin_bytes(rows), "source-only projection")
    else:
        key = (folder / "sealed.jsonl").read_bytes()
        check(sha(key) == SEALS[run], "combined B seal")
        rows = lines(key)
        check(lines(payload) == [{"source": row["source"]} for row in rows], "source-only projection")
        if run == "107-replication":
            author = folder / "author-v2"
            texts = lines((author / "sentences.jsonl").read_bytes())
            gold = lines((author / "key.jsonl").read_bytes())
            groups = {"in_fragment": "in", "out_of_pattern": "out"}
            for t, g, row in zip(texts, gold, rows, strict=True):
                check(t["id"] == g["id"] and row == dict(
                    id=t["id"], source=t["source"], gold=g["expected"],
                    pair=g["pair"], group=groups[g["group"]]), "author alignment")
    return rows, payload


def run_reader(run, payload):
    if run == "108":
        snapshot = ROOT / "frozen/9bb76a8"
        command = ["tools/induce.py", "--lessons", str(ROOT / run / "A.jsonl")]
    else:
        snapshot = ROOT / "frozen/041a055"
        command = ["tools/reformulate.py"]

    def invoke(mode, data=b""):
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", *command, mode],
                              cwd=snapshot, input=data, capture_output=True, timeout=180)
        check(proc.returncode == 0, f"{run} {mode} exited {proc.returncode}: "
              + proc.stderr.decode("utf-8", errors="replace")[-500:])
        return proc.stdout

    dry = invoke("--dry-run")
    if run == "108":
        check(json.loads(dry) == read_json(ROOT / run / "dry.json"), "dry run")
    else:
        # The historic hash was taken from Windows stdout, with CRLF.
        original = read_json(ROOT / "107-initial/started.json")
        check(sha(dry.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")) == original["dry"], "dry run")
    return invoke("--jsonl", payload)


def score(run, rows, data):
    folder = ROOT / run
    if run == "107-initial":
        import score333
        result = score333.grade(rows, lines(data))
        saved = read_json(folder / "report.json")
        check(saved.pop("metadata") == read_json(folder / "started.json"), "run metadata")
        check(saved == result, "initial report")
        return {"all": result["arms"]}, result["passed"]
    if run == "107-replication":
        import score_rep
        result, detail = score_rep.grade(rows, [score_rep.unpack(s) for s in data.splitlines()])
        check(detail == read_json(folder / "detail.json"), "replication detail")
        check(result == read_json(folder / "summary.json"), "replication report")
        tables = {}
        for group in score_rep.GROUPS:
            tables[group] = {}
            for arm in score_rep.ARMS:
                correct, abstained, errors, pairs = result[group][arm]
                tables[group][arm] = dict(exact=correct, abstained=abstained, wrong=errors,
                                          complete_pairs=pairs)
        return tables, result["decision"] == "PASS"
    import aggregate335
    import evaluate335
    result = aggregate335.summarize(rows, evaluate335.jsonlines(data, 48))
    check(result == read_json(folder / "summary.json"), "induction report")
    return {g: result[g]["arms"] for g in (*evaluate335.GROUPS, "all")}, result["decision"] == "PASS"


def reproduce(run, scores_only):
    sys.path.insert(0, str(ROOT / run))
    try:
        rows, payload = inputs(run)
        raw = (ROOT / run / "predictions.jsonl").read_bytes()
        tables, passed = score(run, rows, raw)
        if not scores_only:
            fresh = run_reader(run, payload)
            check(fresh.replace(b"\r\n", b"\n") == raw.replace(b"\r\n", b"\n"),
                  f"{run} output differs from the original predictions")
        print(f"{run}: {len(rows)} rows, {'PASS' if passed else 'STOP'} (original decision)")
        for group, arms in tables.items():
            for name, a in arms.items():
                counts = (a["exact"], a.get("abstained", a.get("abstain")),
                          a.get("wrong", a.get("errors")), a.get("complete_pairs", a.get("pairs_exact")))
                print(f"  {group:12} {name:10} " + " / ".join(map(str, counts)))
    finally:
        sys.path.pop(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores-only", action="store_true", help="skip fresh predictions")
    parser.add_argument("--run", choices=RUNS, help="run one evaluation after verifying the package")
    args = parser.parse_args()
    verify_files()
    print("SHA-256 OK. Counts: exact / abstentions / errors / complete pairs")
    for run in ([args.run] if args.run else RUNS):
        reproduce(run, args.scores_only)
    print("VERIFIED: archived scores" + ("" if args.scores_only else " and fresh predictions"))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"NOT REPRODUCED: {exc}")
