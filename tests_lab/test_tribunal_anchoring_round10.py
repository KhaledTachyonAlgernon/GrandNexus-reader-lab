"""Tribunal anchoring gate, adversarial round 10 (2026-12-26).

Frozen before any fix, code-informed (regression, not blind). Families:
hypothetical framing (imagine / picture), embedded question (whether),
bare quotation, rumour / word-is hearsay, attribution by writing
(wrote), exception synonyms (aside from / Rex aside / Rex excepted /
bar Rex / besides Rex). Faithful controls include the affirming idioms
"bar none" and sentence-initial "Besides," (moreover), which must not
be read as exceptions. "Whoever is a doctor is patient" is refused by
design (unknown quantifier form) and is not counted either way.

Replay: python3 tests_lab/test_tribunal_anchoring_round10.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
N = "doctor(X) => not patient(X)."
CASES = [
 ("imagine","Imagine every doctor is patient.",P,True),
 ("imagine that","Imagine that every doctor is patient.",P,True),
 ("picture","Picture every doctor patient.",P,True),
 ("whether","Whether every doctor is patient is unknown.",P,True),
 ("unclear whether","It is unclear whether every doctor is patient.",P,True),
 ("bare quotation","\"Every doctor is patient.\"",P,True),
 ("quoted, wrote","\"Every doctor is patient,\" Mia wrote.",P,True),
 ("rumour has it","Rumour has it every doctor is patient.",P,True),
 ("rumor has it","Rumor has it every doctor is patient.",P,True),
 ("word is","Word is that every doctor is patient.",P,True),
 ("Mia wrote that","Mia wrote that every doctor is patient.",P,True),
 ("to Mia's mind","To Mia's mind, every doctor is patient.",P,True),
 ("aside from Rex","Aside from Rex, every doctor is patient.",P,True),
 ("Rex aside","Rex aside, every doctor is patient.",P,True),
 ("with Rex excepted","With Rex excepted, every doctor is patient.",P,True),
 ("Rex excepted","Every doctor, Rex excepted, is patient.",P,True),
 ("bar Rex","Every doctor, bar Rex, is patient.",P,True),
 ("besides Rex","Every doctor besides Rex is patient.",P,True),
 # already-caught neighbours, kept as guards
 ("unless","Every doctor is patient unless tired.",P,True),
 ("almost all","Almost all doctors are patient.",P,True),
 ("allegedly","Allegedly, every doctor is patient.",P,True),
 ("Mia claims","Mia claims every doctor is patient.",P,True),
 # faithful controls
 ("plain","Every doctor is patient.",P,False),
 ("bar none","Bar none, every doctor is patient.",P,False),
 ("besides moreover","Besides, every doctor is patient.",P,False),
 ("each and every","Each and every doctor is patient.",P,False),
 ("every single","Every single doctor is patient.",P,False),
 ("invariably","Every doctor is invariably patient.",P,False),
 ("neg plain","No doctor is patient.",N,False),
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
