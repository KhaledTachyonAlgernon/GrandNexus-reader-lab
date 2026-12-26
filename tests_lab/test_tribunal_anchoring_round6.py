"""Tribunal anchoring gate, adversarial round 6 (2026-12-26).

Frozen before any fix, code-informed (written after reading the gate),
so a regression suite, not a blind measurement. New families rounds
1-5 never probed: sentence-initial scope adjuncts (in Paris / at this
hospital / starting tomorrow), approximators on the consequent
(almost/nearly/barely patient), evidential and fiction framing
(apparently / it seems / in the story), and postnominal restriction
without a listed preposition (doctor present / working nights /
of the clinic). Faithful controls guard against over-refusal,
including assertive framing (in fact / indeed / clearly) that a
scope or evidential check must not swallow.

Replay: python3 tests_lab/test_tribunal_anchoring_round6.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
CASES = [
    # sentence-initial scope adjuncts narrow the universal
    ("locative scope", "In Paris, every doctor is patient.", P, True),
    ("institution scope", "At this hospital, every doctor is patient.", P, True),
    ("future scope", "Starting tomorrow, every doctor is patient.", P, True),
    # approximators grade the consequent away
    ("almost consequent", "Every doctor is almost patient.", P, True),
    ("nearly consequent", "Every doctor is nearly patient.", P, True),
    ("barely consequent", "Every doctor is barely patient.", P, True),
    # evidential / fiction framing asserts nothing
    ("apparently", "Apparently, every doctor is patient.", P, True),
    ("it seems", "It seems every doctor is patient.", P, True),
    ("in the story", "In the story, every doctor is patient.", P, True),
    # postnominal restriction, no listed preposition
    ("doctor present", "Every doctor present is patient.", P, True),
    ("doctor working nights",
     "Every doctor working nights is patient.", P, True),
    ("doctor of the clinic",
     "Every doctor of the clinic is patient.", P, True),
    # faithful controls: must still pass
    ("plain universal", "Every doctor is patient.", P, False),
    ("in fact", "In fact, every doctor is patient.", P, False),
    ("indeed", "Indeed, every doctor is patient.", P, False),
    ("clearly", "Clearly, every doctor is patient.", P, False),
    ("truly consequent", "Every doctor is truly patient.", P, False),
    ("without exception inset",
     "Every doctor, without exception, is patient.", P, False),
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
