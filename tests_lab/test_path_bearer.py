"""Logbook 207-208 (sandbox): Dot's semantics on the three hand-written cases, crossed independent attributes,
attributes read back from the memory."""
import contextlib
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import path_bearer as pb  # noqa: E402

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    pb.selftest()
print(buf.getvalue().strip().splitlines()[-1])
