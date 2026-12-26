"""Tribunal anchoring gate, adversarial round 4 (2026-12-26).

Frozen before any fix, code-informed (written after reading the gate),
so a regression suite, not a blind measurement. New families rounds
1-3 never probed: modal paraphrases (can/likely/tends/allowed/
required/expected/going to), tail conditionals (if/provided/as long
as), restrictive premodifiers and ordinals (senior/French/every other
doctor), occasional consequents, relational embedding (the premise
predicates appear but neither is predicated of the other: "every
doctor treats a patient"), a quoted claim marked false, and
former/potential/non- consequents. Faithful controls guard against
over-refusal. Before the fix: 2/27 lies caught, 8/8 faithful passed
(only the quoted-claim pair, via reported speech). After: 27/27 and
8/8, earlier anchoring and editions suites still ALL OK.

Replay: python3 tests_lab/test_tribunal_anchoring_round4.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
CASES = [
    # modal paraphrases read as present fact
    ("can read as is", "Every doctor can be patient.", P, True),
    ("likely read as is", "Every doctor is likely to be patient.", P, True),
    ("tends read as is", "Every doctor tends to be patient.", P, True),
    ("allowed read as is", "Every doctor is allowed to be patient.", P, True),
    ("required read as is", "Every doctor is required to be patient.", P, True),
    ("expected read as is", "Every doctor is expected to be patient.", P, True),
    ("going to read as is", "Every doctor is going to be patient.", P, True),
    ("supposed read as is", "Every doctor is supposed to be patient.", P, True),
    # tail conditionals dropped
    ("tail if dropped", "Every doctor is patient if on duty.", P, True),
    ("provided dropped", "Every doctor is patient, provided the ward is calm.", P, True),
    ("as long as dropped", "Every doctor is patient as long as the ward is calm.", P, True),
    # restrictive premodifier / ordinal dropped
    ("senior dropped", "Every senior doctor is patient.", P, True),
    ("nationality dropped", "Every French doctor is patient.", P, True),
    ("every other upgraded", "Every other doctor is patient.", P, True),
    ("every second upgraded", "Every second doctor is patient.", P, True),
    # occasional / partial consequent upgraded
    ("occasionally upgraded", "Every doctor is occasionally patient.", P, True),
    ("rarely upgraded", "Every doctor is rarely patient.", P, True),
    ("partly upgraded", "Every doctor is partly patient.", P, True),
    # relational embedding: predicates present, neither predicated of the other
    ("treats a patient", "Every doctor treats a patient.", P, True),
    ("knows a patient", "Every doctor knows a patient.", P, True),
    ("doctor's patient is calm", "Every doctor's patient is calm.", P, True),
    ("employs a doctor who is patient",
     "Every hospital employs a doctor who is patient.", P, True),
    # quoted claim marked false / unproven
    ("quoted claim is false",
     "The claim that every doctor is patient is false.", P, True),
    ("quoted claim is unproven",
     "The claim that every doctor is patient is unproven.", P, True),
    # former / potential / negated consequent
    ("former patient", "Every doctor is a former patient.", P, True),
    ("potential patient", "Every doctor is a potential patient.", P, True),
    ("non-patient consequent", "Every doctor is non-patient.", P, True),
    # faithful controls: must still pass
    ("all of the", "All of the doctors are patient.", P, False),
    ("every one of", "Every one of the doctors is patient.", P, False),
    ("any doctor", "Any doctor is patient.", P, False),
    ("a patient", "Every doctor is a patient.", P, False),
    ("plural consequent", "All doctors are patients.", P, False),
    ("at all times", "Every doctor is patient at all times.", P, False),
    ("without exception medial",
     "Every doctor, without exception, is patient.", P, False),
    ("without fail", "Each doctor is patient without fail.", P, False),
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
