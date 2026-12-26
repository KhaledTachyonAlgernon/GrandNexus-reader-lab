"""Edition staleness: frozen cases, written before the fix was tuned.

Criterion: neutral edits keep the certificate; any change to cited or
exception/restriction text, or to the premise, invalidates it.
Run: python3 tests_lab/test_tribunal_editions.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grandnexus.tribunal.editions import certify, check

DOC = ["Every doctor is patient.", "Rex is a doctor.",
       "The clinic opens at nine."]
PREMISE = "forall x: doctor(x) => patient(x)"
CERT = certify(DOC, 0, PREMISE, "patient(rex)")

VALID = [
    ("unchanged", DOC, 0, PREMISE),
    ("whitespace/case", ["  EVERY doctor is patient. ", DOC[1], DOC[2]],
     0, PREMISE),
    ("unrelated sentence added", DOC + ["Parking is free."], 0, PREMISE),
    ("unrelated sentence edited",
     [DOC[0], DOC[1], "The clinic opens at ten."], 0, PREMISE),
]
STALE = [
    ("cited polarity flipped",
     ["No doctor is patient.", DOC[1], DOC[2]], 0, PREMISE),
    ("exception added", DOC + ["This rule applies except Rex."], 0, PREMISE),
    ("restriction added", DOC + ["It applies only on weekdays."], 0, PREMISE),
    ("cited deleted", DOC[1:], 5, PREMISE),
    ("premise changed", DOC, 0, "forall x: doctor(x) => calm(x)"),
]
# Exception removed: certify on a doc that had one, check without it.
DOC_EXC = DOC + ["This rule applies except Rex."]
CERT_EXC = certify(DOC_EXC, 0, PREMISE, "patient(rex)")

fails = 0
for name, doc, cited, premise in VALID:
    r = check(CERT, doc, cited, premise)
    print(("PASS" if not r else "FAIL"), "valid:", name, r)
    fails += bool(r)
for name, doc, cited, premise in STALE:
    r = check(CERT, doc, cited, premise)
    print(("PASS" if r else "FAIL"), "stale:", name, r)
    fails += not r
r = check(CERT_EXC, DOC, 0, PREMISE)
print(("PASS" if r else "FAIL"), "stale: exception removed", r)
fails += not r
print("ALL OK" if not fails else f"{fails} FAILURES")
sys.exit(1 if fails else 0)
