"""Logbook 221-222: path_conjecture() prototype checks T1-T6 (hand-built development scenario, 0 API call)."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
out = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "tools" / "path_conjecture_trial.py")], capture_output=True, text=True)
res = json.loads((ROOT / "tests_lab" / "resultats" / "path_mining" / "path_conjecture_trial.json").read_text(encoding="utf-8"))
bad = [k for k, v in res["checks"].items() if not v]
assert out.returncode == 0 and not bad, (bad, out.stdout[-500:], out.stderr[-500:])
print("ALL OK")
