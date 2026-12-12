"""Logbook 205-206 (sandbox): contextual path rules: situations typed as planned, kinds read back from the memory,
a pair in an excluded scope is held back with its reason."""
import contextlib
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import path_context as pc  # noqa: E402

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    pc.selftest()
print(buf.getvalue().strip().splitlines()[-1])
