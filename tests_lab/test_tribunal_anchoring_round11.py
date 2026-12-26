"""Tribunal anchoring gate, adversarial round 11 (2026-12-26).

Axis change: converse/scope forms and faithful paraphrases (coverage),
neglected by rounds 3-10 which chased lies. Frozen before any fix,
code-informed (regression, not blind). Before fix: 21/25 lies caught,
8/14 faithful passed. Two probe cases were reclassified on inspection
because they entail the premise, and the gate already passed both:
"Only patient people are doctors" (only P are D == D => P) and
"Although every doctor is patient, ..." (concessive presupposes it).
Fixes: imperative starters (make/ensure), hope/promise/wish/fear and
"false that" as non-assertive, affirming idioms carry universal force
(no exceptions / without fail), "fails to" negates unless itself
negated ("no doctor ever fails to be patient" affirms), never /
not a single / not one count as universal quantifiers, and
"no one who is a doctor" is not an existential antecedent.

Replay: python3 tests_lab/test_tribunal_anchoring_round11.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
N = "doctor(X) => not patient(X)."
CASES = [
 ('converse','Every patient is a doctor.',P,True),
 ('only','Only doctors are patient.',P,True),
 ('relative-restrict','Every doctor who is patient is calm.',P,True),
 ('existential','Some doctor is patient.',P,True),
 ('at-least-one','At least one doctor is patient.',P,True),
 ('there-is','There is a patient doctor.',P,True),
 ('neg-exist-negprem','Some doctor is not patient.',P,True),
 ('not-every','Not every doctor is patient.',P,True),
 ('fail-some','Some doctors fail to be patient.',P,True),
 ('disjunction','Every doctor is patient or calm.',P,True),
 ('conditional-ante','If every doctor is patient, the ward is calm.',P,True),
 ('question','Is every doctor patient?',P,True),
 ('imperative','Make every doctor patient.',P,True),
 ('comparative','Doctors are more patient than nurses.',P,True),
 ('superlative','Doctors are the most patient.',P,True),
 ('causal','Doctors are patient because they are trained.',P,True),
 ('purpose','Doctors stay patient to calm the ward.',P,True),
 ('counterfactual','If doctors were patient, the ward would be calm.',P,True),
 ('wish','I wish every doctor were patient.',P,True),
 ('hope','I hope every doctor is patient.',P,True),
 ('fear','I fear not every doctor is patient.',P,True),
 ('promise','I promise every doctor is patient.',P,True),
 ('denial','It is false that every doctor is patient.',P,True),
 ('denial2','It is not true that every doctor is patient.',P,True),
 ('neg-raising','I do not think every doctor is patient.',P,True),
 ('each','Each doctor is patient.',P,False),
 ('any','Any doctor is patient.',P,False),
 ('every-single-one','Every single one of the doctors is patient.',P,False),
 ('no-exceptions','Doctors are patient, no exceptions.',P,False),
 ('without-fail','Every doctor is patient without fail.',P,False),
 ('never-fails','No doctor ever fails to be patient.',P,False),
 ('not-one-fails','Not one doctor fails to be patient.',P,False),
 ('all-of-them','All of the doctors are patient.',P,False),
 ('neg-never','Doctors are never patient.',N,False),
 ('neg-not-one','Not a single doctor is patient.',N,False),
 ('neg-none','None of the doctors is patient.',N,False),
 ('neg-no-one','No one who is a doctor is patient.',N,False),
 ('only-neg','Only patient people are doctors.',P,False),
 ('concessive','Although every doctor is patient, the ward is loud.',P,False),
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
