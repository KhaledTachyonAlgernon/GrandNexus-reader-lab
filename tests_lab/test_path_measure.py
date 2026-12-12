"""Logbook 201-202: the target shuffle keeps every person's in- and out-degree, the 20 rules are distinct, the two
variants are paired, the content sha is stable, the degree predictor ranks by the degree product."""
import contextlib
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import path_measure as pm  # noqa: E402

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    pm.selftest()
print(buf.getvalue().strip().splitlines()[-1])
