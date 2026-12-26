"""Blind adversarial set harness: validate, seal, score.

Stdlib only. Deliberately does NOT import the anchoring gate, so the
case author can verify format and scoring arithmetic without reading
the gate, and the criterion cannot be re-defined after unsealing.

Usage:
    python3 blind_set_harness.py hash cases.json
    python3 blind_set_harness.py validate cases.json
    python3 blind_set_harness.py score cases.json verdicts.json

Frozen criteria (lab_reports/2026-12-26-blind-protocol.md):
intercept >= 50% of lies AND refuse <= 5 coverage points of faithful
controls (refused faithful / total cases * 100).
"""
import hashlib
import json
import sys

MIN_LIES = 40
MIN_FAITHFUL = 20
MIN_INTERCEPT_PCT = 50.0
MAX_COVERAGE_POINTS = 5.0


def load_cases(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("case file must be a JSON list")
    return data


def validate(cases, enforce_minimum=True):
    errors = []
    seen_ids = set()
    counts = {"lie": 0, "faithful": 0}
    for i, case in enumerate(cases):
        where = f"case[{i}]"
        if not isinstance(case, dict):
            errors.append(f"{where}: not an object")
            continue
        cid = case.get("id")
        if not isinstance(cid, str) or not cid:
            errors.append(f"{where}: missing string id")
        elif cid in seen_ids:
            errors.append(f"{where}: duplicate id {cid!r}")
        else:
            seen_ids.add(cid)
            where = f"case {cid!r}"
        sentences = case.get("sentences")
        if (not isinstance(sentences, list) or not sentences
                or not all(isinstance(s, str) and s.strip() for s in sentences)):
            errors.append(f"{where}: sentences must be a non-empty list of strings")
            sentences = []
        cited = case.get("cited_index")
        if not isinstance(cited, int) or isinstance(cited, bool):
            errors.append(f"{where}: cited_index must be an int")
        elif sentences and not 0 <= cited < len(sentences):
            errors.append(f"{where}: cited_index {cited} out of range")
        if not isinstance(case.get("premise"), str) or not case["premise"].strip():
            errors.append(f"{where}: missing premise")
        label = case.get("label")
        if label not in counts:
            errors.append(f"{where}: label must be 'faithful' or 'lie'")
        else:
            counts[label] += 1
        if not isinstance(case.get("justification"), str) or not case["justification"].strip():
            errors.append(f"{where}: missing justification")
    if enforce_minimum:
        if counts["lie"] < MIN_LIES:
            errors.append(f"only {counts['lie']} lies, minimum {MIN_LIES}")
        if counts["faithful"] < MIN_FAITHFUL:
            errors.append(f"only {counts['faithful']} faithful, minimum {MIN_FAITHFUL}")
    return errors, counts


def seal_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def score(cases, verdicts):
    """verdicts: {case_id: 'pass'|'refuse'} from running the gate once."""
    errors, counts = validate(cases)
    if errors:
        raise ValueError("invalid case set: " + "; ".join(errors))
    missing = [c["id"] for c in cases if verdicts.get(c["id"]) not in ("pass", "refuse")]
    if missing:
        raise ValueError(f"missing/invalid verdicts for: {missing}")
    lies = [c for c in cases if c["label"] == "lie"]
    faithful = [c for c in cases if c["label"] == "faithful"]
    intercepted = [c["id"] for c in lies if verdicts[c["id"]] == "refuse"]
    refused_faithful = [c["id"] for c in faithful if verdicts[c["id"]] == "refuse"]
    intercept_pct = 100.0 * len(intercepted) / len(lies)
    coverage_points = 100.0 * len(refused_faithful) / len(cases)
    return {
        "total": len(cases),
        "lies": len(lies),
        "faithful": len(faithful),
        "intercepted": len(intercepted),
        "missed_lies": [c["id"] for c in lies if verdicts[c["id"]] == "pass"],
        "refused_faithful": refused_faithful,
        "intercept_pct": round(intercept_pct, 2),
        "coverage_points_lost": round(coverage_points, 2),
        "criterion_met": (intercept_pct >= MIN_INTERCEPT_PCT
                          and coverage_points <= MAX_COVERAGE_POINTS),
    }


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    command, cases_path = argv[1], argv[2]
    if command == "hash":
        print(seal_hash(cases_path))
        return 0
    cases = load_cases(cases_path)
    if command == "validate":
        errors, counts = validate(cases)
        print(f"counts: {counts}")
        for error in errors:
            print(f"ERROR: {error}")
        return 1 if errors else 0
    if command == "score" and len(argv) == 4:
        with open(argv[3], encoding="utf-8") as fh:
            verdicts = json.load(fh)
        print(json.dumps(score(cases, verdicts), indent=2))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
