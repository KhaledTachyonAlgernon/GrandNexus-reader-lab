from pathlib import Path
import hashlib,json,subprocess,sys
import evaluate335 as e
from aggregate335 import summarize
def digest(b):
    return hashlib.sha256(b).hexdigest()

def validate():
    expected=json.loads(Path("expected.json").read_bytes())
    for name,value in expected.items():
        if name=="a_key":
            continue
        data=Path(name).read_bytes()
        if name=="tools/induce.py":
            data=data.replace(b"\r\n",b"\n")
        e.require(digest(data)==value,"hash mismatch")
    raw_a, raw_key=Path("A.jsonl").read_bytes(), Path("key.jsonl").read_bytes()
    e.require(e.seal(raw_a,raw_key)==expected["a_key"], "changed seal")
    key=e.jsonlines(raw_key,48)
    e.preflight(e.jsonlines(raw_a,24),key)
    e.require(e.stdin_bytes(key)==Path("B.jsonl").read_bytes(), "invalid payload")
    return expected,key

def main():
    exp, key=validate()
    cmd=[sys.executable,"-B","tools/induce.py","--lessons","A.jsonl"]
    dry=Path("dry.json")
    if sys.argv[1:]==["dry"]:
        r=subprocess.run(cmd+["--dry-run"],stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
        e.require(r.returncode==0,"dry-run error")
        dr=json.loads(r.stdout)
        e.require(dr["count"]==24 and dr["lessons_sha256"]==exp["A.jsonl"] and dr["code_sha256_lf"]==exp["tools/induce.py"],"dry-run mismatch")
        with dry.open("xb") as h:
            h.write(r.stdout)
        print("Verified dry run: 24 lessons, both hashes matched.")
        return
    e.require(sys.argv[1:]==["pass"],"bad step")
    dr=json.loads(dry.read_bytes())
    e.require(dr["count"]==24 and dr["lessons_sha256"]==exp["A.jsonl"] and dr["code_sha256_lf"]==exp["tools/induce.py"],"technical hash mismatch")
    with Path("one-pass.lock").open("xb") as h:
        h.write(exp["a_key"].encode())
    target=Path("predictions.jsonl")
    with Path("B.jsonl").open("rb") as inp, target.open("xb") as out, Path("stderr.txt").open("xb") as err:
        r=subprocess.run(cmd+["--jsonl"],stdin=inp,stdout=out,stderr=err,timeout=180)
    e.require(r.returncode==0,"nonzero exit, do not repeat")
    validate()
    raw=target.read_bytes()
    summary=summarize(key,e.jsonlines(raw,48))
    with Path("summary.json").open("x",encoding="ascii") as h:
        json.dump(summary,h)
    print(json.dumps(summary))

if __name__=="__main__":
    main()
