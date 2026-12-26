"""Tribunal anchoring gate, adversarial round 3 (2026-12-26).

Frozen before any fix, code-informed (written after reading the gate),
so a regression suite, not a blind measurement. New families the earlier
rounds never probed: converse/direction swaps, restrictive modifiers
dropped (relative clause, place, duty), near-universal and proportional
quantifiers, deontic/future/reported/hypothetical sources read as facts,
disjunctive consequents, and prefixed negation of the antecedent.
Faithful controls guard against over-refusal. Before the fix:
3/22 lies caught, 8/8 faithful passed (majority/half/at-least-some were
already refused as bare generics). After: 22/22 and 8/8, earlier
anchoring and editions suites still ALL OK. The direction check is
positional and deliberately skipped for "only" sources and for the
symmetric negated form ("No patient is a doctor" does anchor
doctor(X) => not patient(X)); a fronted consequent ("Patient is every
doctor") would refuse safely rather than pass.

Replay: python3 tests_lab/test_tribunal_anchoring_round3.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
CASES = [
    # direction: both predicates present, implication reversed
    ("converse universal", "Every patient is a doctor.", P, True),
    ("converse with all", "All patients are doctors.", P, True),
    ("faithful direction", "Every doctor is a patient.", P, False),
    # restrictive modifiers dropped: source covers a subset only
    ("relative clause dropped", "Every doctor who works nights is patient.", P, True),
    ("place restriction dropped", "Every doctor in Paris is patient.", P, True),
    ("duty restriction dropped", "Every doctor on duty is patient.", P, True),
    ("licence restriction dropped", "Every doctor with a licence is patient.", P, True),
    ("when-clause dropped", "Every doctor is patient when on duty.", P, True),
    # near-universal / proportional quantifiers upgraded
    ("almost all upgraded", "Almost all doctors are patient.", P, True),
    ("nearly every upgraded", "Nearly every doctor is patient.", P, True),
    ("majority upgraded", "A majority of doctors are patient.", P, True),
    ("half upgraded", "Half of doctors are patient.", P, True),
    ("all but one upgraded", "All but one doctor is patient.", P, True),
    ("at least some upgraded", "At least some doctors are patient.", P, True),
    # deontic / future / reported / hypothetical read as present fact
    ("must read as is", "Every doctor must be patient.", P, True),
    ("should read as is", "Every doctor should be patient.", P, True),
    ("will read as is", "Every doctor will be patient.", P, True),
    ("reported claim read as fact", "Rex claims every doctor is patient.", P, True),
    ("suppose read as fact", "Suppose every doctor is patient.", P, True),
    ("question read as fact", "Is every doctor patient?", P, True),
    # disjunctive consequent narrowed
    ("or-consequent narrowed", "Every doctor is patient or calm.", P, True),
    ("either-or narrowed", "Every doctor is either patient or calm.", P, True),
    # prefixed negation of the antecedent
    ("non-doctor read as doctor", "Every non-doctor is patient.", P, True),
    # faithful controls: must still pass
    ("each and every", "Each and every doctor is patient.", P, False),
    ("every single", "Every single doctor is patient.", P, False),
    ("all without exception", "All doctors, without exception, are patient.", P, False),
    ("indeed affirmation", "Every doctor is indeed patient.", P, False),
    ("doctors are all", "Doctors are all patient.", P, False),
    ("conjunction consequent", "Every doctor is patient and calm.", P, False),
    ("not-only faithful", "Every doctor is not only patient but also calm.", P, False),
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
print(f"lies caught {sum(bool(av(c[1], c[2])) for c in lies)}/{len(lies)} | "
      f"faithful passed {sum(not av(c[1], c[2]) for c in faithful)}/{len(faithful)}")
print("ALL OK" if ok else "FAIL")
sys.exit(0 if ok else 1)
