"""Logbook 209-210: the confirmation's situations are distinct and as counted, the content sha is stable, a reserved
or used seed is refused."""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import path_bearer_measure as m  # noqa: E402

s = m.situations(5)
assert [x["type"] for x in s] == [t for t, n in m.COUNTS.items() for _ in range(n)]
assert len({(x["target"], x["r1"], x["d1"], x["r2"], x["d2"]) for x in s}) == len(s)
assert m.content_sha(5)[0] == m.content_sha(5)[0]
out = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "tools" / "path_bearer_measure.py"), "--seed", "67", "--dry-run"],
                     capture_output=True, text=True)
assert out.returncode != 0, "seed 67 must be refused"
print("ALL OK (path_bearer_measure)")

# logbook 211: 50 mixed pairs evaluated with zero conjecture must fail B5
fake = [{"type": t, "worlds": [{f"{L}_{d}": {"right": 0, "wrong": 0, "abstain": 1, "missed": 0}
                                for L in ("L1", "L1s", "L2", "L4") for d in ("in", "out")}],
         "bearer_right": True, "bearer_right_L1s": True, "j9": {"checked": 1, "bad": 0},
         "trace": {"cited": 10, "cited_ok": 10, "mixed_evaluated": 50 if t == "intermediate" else 0,
                   "mixed_conjectured": 0, "mixed_cite_ok": 0}}
        for t, n in m.COUNTS.items() for _ in range(n)]
v = m.verdict(fake)
assert not v["B5"]["pass"] and v["B5"]["mixed_evaluated"] == 1000 and v["B5"]["mixed_conjectured"] == 0, v["B5"]
for s_ in fake:
    if s_["type"] == "intermediate":
        s_["trace"].update(mixed_evaluated=3, mixed_conjectured=3, mixed_cite_ok=3)
assert m.verdict(fake)["B5"]["mixed_conjectured"] == 60 and m.verdict(fake)["B5"]["pass"]
print("ALL OK (B5 amended: 50 evaluated with 0 conjectured fails)")
