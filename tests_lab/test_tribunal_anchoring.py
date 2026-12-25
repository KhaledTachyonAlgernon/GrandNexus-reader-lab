"""Tribunal anchoring gate (laboratory): a premise must agree with its source.

Offline, English only. A coherent lie -- a premise that inverts its cited
source and then reasons flawlessly -- must be caught before certification.
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

CASES = [
    ("inverted polarity caught", "No doctor is patient.",
     "doctor(X) => patient(X).", True),
    ("faithful universal passes", "Every doctor is patient.",
     "doctor(X) => patient(X).", False),
    ("dropped exception caught", "Every doctor is patient except Rex.",
     "doctor(X) => patient(X).", True),
    ("faithful negation passes", "No doctor is patient.",
     "doctor(X) => not patient(X).", False),
    ("invented negation caught", "Every doctor is patient.",
     "doctor(X) => not patient(X).", True),
]

ok = True
for name, source, premise, expect_violation in CASES:
    got = bool(av(source, premise))
    good = got == expect_violation
    ok &= good
    print(("PASS " if good else "FAIL ") + name)
print("ALL OK" if ok else "FAIL")
sys.exit(0 if ok else 1)
