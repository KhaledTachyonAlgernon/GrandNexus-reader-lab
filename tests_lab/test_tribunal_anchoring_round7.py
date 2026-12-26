"""Tribunal anchoring gate, adversarial round 7 (2026-12-26).

Frozen before any fix, code-informed (written after reading the gate),
so a regression suite, not a blind measurement. New families rounds
1-6 never probed, all weakening the source *after* or *around* the
consequent rather than before the class noun: tail scope adjuncts
(patient on Mondays / in Paris / at work / today / for now), hedge
phrases (in general / as a rule / in principle / by and large),
attitude and appearance verbs (believed/thought/considered to be,
seems/appears, according to), future and deontic paraphrases
(would be / about to / yet to / has to / is to / meant to),
occasional tails (at times / from time to time / now and then),
degree approximators (sort of / kind of / a bit / fairly / rather /
more or less), and negation scope over a conjunction ("No doctor is
patient and calm" does not anchor not-patient; the disjunctive twin
"No doctor is patient or calm" does). Faithful controls guard
against over-refusal: factive "known to be", assertive tails
(in fact / at all times / in every respect), positive conjunction.

Replay: python3 tests_lab/test_tribunal_anchoring_round7.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
N = "doctor(X) => not patient(X)."
CASES = [
    # tail scope adjuncts narrow the universal after the consequent
    ("weekday scope", "Every doctor is patient on Mondays.", P, True),
    ("place scope", "Every doctor is patient in Paris.", P, True),
    ("work scope", "Every doctor is patient at work.", P, True),
    ("today scope", "Every doctor is patient today.", P, True),
    ("for now scope", "Every doctor is patient for now.", P, True),
    ("only weekday", "Every doctor is patient only on Mondays.", P, True),
    # hedge phrases assert less than the premise
    ("in general", "Every doctor is patient in general.", P, True),
    ("as a rule", "Every doctor is patient as a rule.", P, True),
    ("in principle", "Every doctor is patient in principle.", P, True),
    ("by and large", "Every doctor is patient by and large.", P, True),
    # attitude / appearance / attribution assert nothing themselves
    ("believed to be", "Every doctor is believed to be patient.", P, True),
    ("thought to be", "Every doctor is thought to be patient.", P, True),
    ("considered", "Every doctor is considered patient.", P, True),
    ("seems", "Every doctor seems patient.", P, True),
    ("appears", "Every doctor appears patient.", P, True),
    ("according to",
     "Every doctor is patient, according to the report.", P, True),
    # future / deontic paraphrases are not present assertions
    ("would be", "Every doctor would be patient.", P, True),
    ("about to", "Every doctor is about to be patient.", P, True),
    ("yet to", "Every doctor is yet to be patient.", P, True),
    ("has to", "Every doctor has to be patient.", P, True),
    ("is to", "Every doctor is to be patient.", P, True),
    ("meant to", "Every doctor is meant to be patient.", P, True),
    # occasional tails
    ("at times", "Every doctor is patient at times.", P, True),
    ("from time to time",
     "Every doctor is patient from time to time.", P, True),
    ("now and then", "Every doctor is patient now and then.", P, True),
    # degree approximators grade the consequent away
    ("sort of", "Every doctor is sort of patient.", P, True),
    ("kind of", "Every doctor is kind of patient.", P, True),
    ("a bit", "Every doctor is a bit patient.", P, True),
    ("fairly", "Every doctor is fairly patient.", P, True),
    ("rather", "Every doctor is rather patient.", P, True),
    ("more or less", "Every doctor is more or less patient.", P, True),
    # negation over a conjunction denies only the conjunction
    ("negated conjunction", "No doctor is patient and calm.", N, True),
    # faithful controls: must still pass
    ("plain universal", "Every doctor is patient.", P, False),
    ("known to be", "Every doctor is known to be patient.", P, False),
    ("in fact tail", "Every doctor is patient in fact.", P, False),
    ("at all times", "Every doctor is patient at all times.", P, False),
    ("in every respect",
     "Every doctor is patient in every respect.", P, False),
    ("indeed", "Every doctor is indeed patient.", P, False),
    ("positive conjunction", "Every doctor is patient and calm.", P, False),
    ("disjunctive antecedent",
     "Every doctor or nurse is patient.", P, False),
    ("each and every", "Each and every doctor is patient.", P, False),
    ("without exception",
     "Every doctor is patient without exception.", P, False),
    # negation over a disjunction denies each disjunct: faithful
    ("negated disjunction", "No doctor is patient or calm.", N, False),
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
