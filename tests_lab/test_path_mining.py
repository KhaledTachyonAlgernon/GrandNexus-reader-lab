"""Logbook 199-200 (sandbox): typed two-relation path mining counts each pair once, keeps orientation, the shuffled
control keeps verb counts and out-degrees, and the grammar reader reads every told link back."""
import contextlib
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import path_mining as pm  # noqa: E402

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    pm.selftest()
print(buf.getvalue().strip().splitlines()[-1])
