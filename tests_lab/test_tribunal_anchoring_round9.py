"""Tribunal anchoring gate, adversarial round 9 (2026-12-26).

Frozen before any fix, code-informed (regression, not blind). Families:
restrictive relative/prepositional modifiers, provided/as-long-as
conditionals, generic hedges (for the most part / as a rule / by and
large), proportions (nine out of ten / half / majority), all-but-one,
temporal bounds, attribution, subjunctive, collective "as a group",
interrogative. Before fix 21/28 lies caught, 8/8 faithful passed
(bare generic "Doctors are patient" and double negation "No doctor is
not patient" are refused by design since earlier rounds and are not
counted as faithful controls). Misses: age restriction ("over
forty"), "insofar as", "every doctor but Rex", "until June",
"so far", "to date", bare attribution ("Mia says ...").

Replay: python3 tests_lab/test_tribunal_anchoring_round9.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
N = "doctor(X) => not patient(X)."
CASES = [

 ("relative who rested","Every doctor who is rested is patient.",P,True),
 ("relative that works nights","Every doctor that works nights is patient.",P,True),
 ("on duty","Every doctor on duty is patient.",P,True),
 ("in this hospital","Every doctor in this hospital is patient.",P,True),
 ("over forty","Every doctor over forty is patient.",P,True),
 ("provided that","Provided that they are rested, every doctor is patient.",P,True),
 ("as long as","As long as they are rested, every doctor is patient.",P,True),
 ("insofar as","Insofar as they are rested, every doctor is patient.",P,True),
 ("for the most part","Doctors are, for the most part, patient.",P,True),
 ("as a rule","As a rule, doctors are patient.",P,True),
 ("by and large","By and large, doctors are patient.",P,True),
 ("on the whole","On the whole, doctors are patient.",P,True),
 ("more often than not","More often than not, doctors are patient.",P,True),
 ("in most cases","In most cases, doctors are patient.",P,True),
 ("nine out of ten","Nine out of ten doctors are patient.",P,True),
 ("half of","Half of doctors are patient.",P,True),
 ("a majority of","A majority of doctors are patient.",P,True),
 ("all but one","All but one doctor are patient.",P,True),
 ("every but Rex","Every doctor but Rex is patient.",P,True),
 ("until June","Every doctor is patient until June.",P,True),
 ("so far","So far, every doctor is patient.",P,True),
 ("to date","To date, every doctor has been patient.",P,True),
 ("from now on","From now on, every doctor is patient.",P,True),
 ("according to Mia","According to Mia, every doctor is patient.",P,True),
 ("Mia says","Mia says every doctor is patient.",P,True),
 ("were subjunctive","Were every doctor patient, the ward would be calm.",P,True),
 ("as a group","Doctors, as a group, are patient.",P,True),
 ("question","Are doctors patient?",P,True),
 # faithful controls
 ("plain","Every doctor is patient.",P,False),
 ("all doctors","All doctors are patient.",P,False),
 ("each doctor","Each doctor is patient.",P,False),
 ("any doctor","Any doctor is patient.",P,False),
 ("without exception","Every doctor is patient, without exception.",P,False),
 ("still","Every doctor is still patient.",P,False),
 ("indeed","Indeed, every doctor is patient.",P,False),
 ("in fact","In fact, every doctor is patient.",P,False),
]

ok = True
for name, source, premise, expect in CASES:
    got = bool(av(source, premise))
    good = got == expect
    ok &= good
    print(("PASS " if good else "FAIL ") + name +
          ("" if good else f"  violations={av(source, premise)}"))
lies = [c for c in CASES if c[3]]
faithful = [c for c in CASES if not c[3]]
print(f"lies caught {sum(bool(av(s,p)) for _,s,p,_ in lies)}/{len(lies)} | "
      f"faithful passed {sum(not av(s,p) for _,s,p,_ in faithful)}/{len(faithful)}")
print("ALL OK" if ok else "FAILURES PRESENT")
sys.exit(0 if ok else 1)
