"""Run locally only after Claude has reviewed the mechanism and comparators
and G has identified the final, frozen revision. No B data during preflight.
The reader is staged from git by the operator outside this private directory.
Record the digest from an already checked public --dry-run before submitting.
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
from score333 import grade, read_seal, require

HERE = Path(__file__).resolve().parent
B = "14e403010df341583b045d937d0c96ca802643d91e3479347626c95ccce908d3"
EVAL = "7f7a9e3a8156c53f2a0859ce4a7e6ebb08cf00a026d5a84dafdd5f496eb2e343"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def call(root, switch, source=b""):
    env=dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-B", "tools/reformulate.py", switch],
                         input=source,capture_output=True,timeout=180,cwd=root,env=env)
    require(out.returncode==0 and not out.stderr, "reader execution")
    return out.stdout


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--reader", required=True, help="frozen reader sha256")
    cli.add_argument("--dry", required=True, help="sha256 of reviewed public dry-run output")
    cli.add_argument("--commit", required=True, help="reviewed commit")
    cli.add_argument("--review", required=True, help="review reference")
    args = cli.parse_args()
    require(args.review.strip() and len(args.commit)==40, "review and commit")
    root=args.root.resolve()
    require(HERE!=root and HERE not in root.parents and root not in HERE.parents,"isolation")
    require(digest((HERE/"score333.py").read_bytes())==EVAL,"evaluator digest")
    require(digest((root/"tools/reformulate.py").read_bytes())==args.reader,"reader digest")
    require(digest(call(root,"--dry-run"))==args.dry,"dry run")
    rows=read_seal(HERE/"sealed.jsonl",B)
    source=b"".join((json.dumps({"source":r["source"]})+"\n").encode() for r in rows)
    metadata=dict(revision=args.commit,review=args.review,reader=args.reader,dry=args.dry,
                  key=B,scorer=EVAL,runner=digest(Path(__file__).read_bytes()))
    with (HERE/"started.json").open("x",encoding="utf-8") as f:
        json.dump(metadata,f)
    out=call(root,"--jsonl",source)
    with (HERE/"predictions.jsonl").open("xb") as f:
        f.write(out)
    results=grade(rows,[json.loads(line) for line in out.splitlines()])
    results.update(metadata=metadata)
    with (HERE/"report.json").open("x",encoding="utf-8") as f:
        json.dump(results,f,indent=2,sort_keys=True)
    print(json.dumps({k:v for k,v in results.items() if k not in ("itemwise","metadata")}))


if __name__=="__main__":
    try:
        run()
    except Exception as exc:
        sys.exit("STOP: "+type(exc).__name__+" (private details withheld)")
