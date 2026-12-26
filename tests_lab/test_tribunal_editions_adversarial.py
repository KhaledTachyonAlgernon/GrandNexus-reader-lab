"""Adversarial round on edition-aware certificates (2026-12-26).

Frozen before the fix, code-informed (regression set, not a blind rate).
Criterion: neutral edits keep the certificate; any edit that changes
the ground facts, scope, force, definition or cited text invalidates it.
Run: python3 tests_lab/test_tribunal_editions_adversarial.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grandnexus.tribunal.editions import certify, check

DOC = ["Every doctor is patient.", "Rex is a doctor.",
       "The clinic opens at nine."]
PREMISE = "forall x: doctor(x) => patient(x)"
CERT = certify(DOC, 0, PREMISE, "patient(rex)")
DOC_EXC = DOC + ["This rule applies except Rex."]
CERT_EXC = certify(DOC_EXC, 0, PREMISE, "patient(rex)")

# (name, certificate, new doc, cited index passed by caller, premise)
VALID = [
    ("unrelated negation added", CERT,
     DOC + ["The clinic does not open on Sundays."], 0, PREMISE),
    ("unrelated modal added", CERT,
     DOC + ["Visitors may park behind the clinic."], 0, PREMISE),
    ("unrelated no added", CERT, DOC + ["No parking on Mondays."],
     0, PREMISE),
    ("unrelated only/may added", CERT,
     DOC + ["Only visitors with badges may enter."], 0, PREMISE),
    ("identical exception duplicated", CERT_EXC,
     DOC_EXC + ["This rule applies except Rex."], 0, PREMISE),
    ("cited punctuation changed", CERT,
     ["Every doctor is patient!", DOC[1], DOC[2]], 0, PREMISE),
    ("premise spacing changed", CERT, DOC, 0,
     "forall x: doctor(x)=>patient(x)"),
    ("unrelated inserted before cited, index updated", CERT,
     ["Parking is free."] + DOC, 1, PREMISE),
    ("unrelated inserted before cited, index stale", CERT,
     ["Parking is free."] + DOC, 0, PREMISE),
    ("relevant sentences reordered", CERT_EXC,
     [DOC_EXC[3], DOC_EXC[0], DOC_EXC[1], DOC_EXC[2]], 1, PREMISE),
]
STALE = [
    ("ground fact changed", CERT,
     [DOC[0], "Rex is a teacher.", DOC[2]], 0, PREMISE),
    ("ground fact deleted", CERT, [DOC[0], DOC[2]], 0, PREMISE),
    ("exempt added", CERT, DOC + ["Rex is exempt from this rule."],
     0, PREMISE),
    ("suspended added", CERT, DOC + ["This rule is suspended for Rex."],
     0, PREMISE),
    ("outside scope added", CERT,
     DOC + ["Rex is outside the scope of this rule."], 0, PREMISE),
    ("antonym fact added", CERT, DOC + ["Rex remains impatient."],
     0, PREMISE),
    ("future effect added", CERT,
     DOC + ["This rule takes effect next year."], 0, PREMISE),
    ("repealed added", CERT, DOC + ["This rule is repealed."],
     0, PREMISE),
    ("should restatement added", CERT,
     DOC + ["Doctors should be patient."], 0, PREMISE),
    ("definition added", CERT,
     DOC + ["In this document, patient means calm."], 0, PREMISE),
    ("weekday scope restatement added", CERT,
     DOC + ["Doctors are patient on weekdays."], 0, PREMISE),
    ("some quantifier added", CERT, DOC + ["Some doctors are patient."],
     0, PREMISE),
    ("class exemption added", CERT, DOC + ["Night staff are exempt."],
     0, PREMISE),
    ("exception name altered", CERT_EXC,
     DOC + ["This rule applies except Mia."], 0, PREMISE),
    ("cited quantifier weakened", CERT,
     ["Most doctors are patient.", DOC[1], DOC[2]], 0, PREMISE),
    ("ground fact negated", CERT, DOC + ["Rex is not a doctor."],
     0, PREMISE),
]

fails = 0
for name, cert, doc, cited, premise in VALID:
    r = check(cert, doc, cited, premise)
    print(("PASS" if not r else "FAIL"), "valid:", name, r)
    fails += bool(r)
for name, cert, doc, cited, premise in STALE:
    r = check(cert, doc, cited, premise)
    print(("PASS" if r else "FAIL"), "stale:", name, r)
    fails += not r
print("ALL OK" if not fails else f"{fails} FAILURES")
sys.exit(1 if fails else 0)
