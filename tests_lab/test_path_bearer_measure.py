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
