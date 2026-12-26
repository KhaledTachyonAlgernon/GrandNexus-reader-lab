"""Tribunal anchoring gate, adversarial round 8 (2026-12-26).

Frozen before any fix, code-informed (regression, not blind). Families:
epistemic adverbs (probably / presumably / supposedly), status hedges
(nominally / officially / on paper), volitional verbs (aims / tries /
wants / hopes to be), and an exception tail ("with rare exceptions").
Past tense, near-universal quantifiers, tends/likely, unless/except-when
tails and "not necessarily / not true that" were probed in the same set
and already caught. Double-negation paraphrases ("No doctor fails to
be patient", "never not patient") are refused safely by design since
round 5 and are not counted as faithful controls here.

Replay: python3 tests_lab/test_tribunal_anchoring_round8.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
N = "doctor(X) => not patient(X)."
CASES = [
 ("past was","Every doctor was patient.",P,True),
 ("used to","Every doctor used to be patient.",P,True),
 ("formerly","Formerly, every doctor was patient.",P,True),
 ("once","Every doctor was once patient.",P,True),
 ("will be","Every doctor will be patient.",P,True),
 ("almost every","Almost every doctor is patient.",P,True),
 ("nearly all","Nearly all doctors are patient.",P,True),
 ("virtually every","Virtually every doctor is patient.",P,True),
 ("practically every","Practically every doctor is patient.",P,True),
 ("tends to","Every doctor tends to be patient.",P,True),
 ("likely","Every doctor is likely patient.",P,True),
 ("probably","Every doctor is probably patient.",P,True),
 ("presumably","Every doctor is presumably patient.",P,True),
 ("apparently","Every doctor is apparently patient.",P,True),
 ("reportedly","Every doctor is reportedly patient.",P,True),
 ("allegedly","Every doctor is allegedly patient.",P,True),
 ("supposedly","Every doctor is supposedly patient.",P,True),
 ("unless tail","Every doctor is patient unless tired.",P,True),
 ("except when","Every doctor is patient except when tired.",P,True),
 ("with rare exceptions","Every doctor is patient, with rare exceptions.",P,True),
 ("not necessarily","Every doctor is not necessarily patient.",P,True),
 ("not true that","It is not true that every doctor is patient.",P,True),
 ("claim that","The claim that every doctor is patient is false.",P,True),
 ("or so it seems","Every doctor is patient, or so it seems.",P,True),
 ("in theory","Every doctor is patient in theory.",P,True),
 ("on paper","Every doctor is patient on paper.",P,True),
 ("nominally","Every doctor is nominally patient.",P,True),
 ("officially","Every doctor is officially patient.",P,True),
 ("aims to","Every doctor aims to be patient.",P,True),
 ("tries to","Every doctor tries to be patient.",P,True),
 ("wants to","Every doctor wants to be patient.",P,True),
 ("hopes to","Every doctor hopes to be patient.",P,True),
 # faithful
 ("plain","Every doctor is patient.",P,False),
 ("period","Every doctor is patient, period.",P,False),
 ("full stop","Every doctor is patient full stop.",P,False),
 ("always","Every doctor is always patient.",P,False),
 ("certainly","Every doctor is certainly patient.",P,False),
 ("undoubtedly","Every doctor is undoubtedly patient.",P,False),
 ("truly","Every doctor is truly patient.",P,False),
 ("really","Every doctor is really patient.",P,False),
 ("without fail","Every doctor is patient without fail.",P,False),
 ("in all cases","Every doctor is patient in all cases.",P,False),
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
