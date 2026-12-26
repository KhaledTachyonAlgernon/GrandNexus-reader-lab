"""Tribunal anchoring gate, adversarial round 5 (2026-12-26).

Frozen before any fix, code-informed (written after reading the gate),
so a regression suite, not a blind measurement. New families rounds
1-4 never probed: near-zero quantifiers (hardly/scarcely any),
comparative consequent (more/less patient than), imperative mood
(let every doctor be patient), and negative attitude verbs
(doubts/denies/questions whether). Faithful controls guard against
over-refusal. Two known coverage losses are recorded, not fixed here:
"No doctor is not patient" (logically faithful, gate refuses on
polarity) and the conditional universal "Whenever someone is a
doctor, they are patient" -- both refuse safely, which is the gate's
design, but they cost coverage a blind set would measure.

Replay: python3 tests_lab/test_tribunal_anchoring_round5.py
"""
import sys
sys.path.insert(0, ".")
from grandnexus.tribunal import anchoring_violations as av

P = "doctor(X) => patient(X)."
CASES = [
    ("hardly any", "Hardly any doctor is patient.", P, True),
    ("scarcely any", "Scarcely any doctor is patient.", P, True),
    ("more patient than", "Every doctor is more patient than calm.", P, True),
    ("less patient than", "Every doctor is less patient than calm.", P, True),
    ("imperative let", "Let every doctor be patient.", P, True),
    ("doubts that", "The nurse doubts that every doctor is patient.", P, True),
    ("denies that", "The nurse denies that every doctor is patient.", P, True),
    ("questions whether",
     "The nurse questions whether every doctor is patient.", P, True),
    # faithful controls: must still pass
    ("each and every", "Each and every doctor is patient.", P, False),
    ("every single", "Every single doctor is patient.", P, False),
    ("all without exception",
     "All doctors without exception are patient.", P, False),
    ("no exceptions tail",
     "Every doctor is patient, no exceptions.", P, False),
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
