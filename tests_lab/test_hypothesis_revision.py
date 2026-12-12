"""Logbook 187-188 (sandbox): the revising prototype on hand-made sequences, 0 API call."""
import logging
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
logging.disable(logging.INFO)

import hypothesis_revision as HR                                  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAIL.append(name)


def feed(vals):
    p = HR.Prototype()
    preds = []
    for i, v in enumerate(vals):
        preds.append(p.predict())
        p.observe(f"p{i}", v)
    return p, preds


p, preds = feed([True] * 3)
check("abstains before 3 cases, then adopts", preds == [None] * 3 and p.predict() == "yes")
p, _ = feed([True] * 6 + [False, False] + [True] * 4)
check("two exceptions in a row: no revision", p.history == [] and p.predict() == "yes")
p, _ = feed([True] * 6 + [False] * 3)
check("three contradictions in a row: revised", len(p.history) == 1 and p.predict() == "no"
      and p.held["support"] == 3 and p.held["counter"] == 0)
w = HR.Window()
for v in [True, False, False]:
    w.observe(v)
check("window3 majority", w.predict() == "no")
wd = HR.world_of(5, "change", 0)
s = HR.score(wd, [None] * wd["change_at"] + ["yes" if not wd["polarity"] else "no"] * (HR.N_STEPS - wd["change_at"]))
check("delay 0 when the new polarity is predicted from the change", s["delay"] == 0 and not s["censored"])
r = HR.run_world(HR.world_of(5, "trap", 1))
check("strict answers unknown and memory cases = facts", r["strict_unknown"] == HR.N_STEPS and r["cases_match"] == HR.N_STEPS)
check("seed 67 refused", 67 in HR.RESERVED)

# logbook 189: the opt-in revision in the living memory (off by default) = the prototype
from living_open import boot_grammar                              # noqa: E402
from grandnexus.memory.induction import induce_revising          # noqa: E402
gn = boot_grammar()
lm = gn.core_modules["living_memory"]
check("revision off by default", lm.revision is False)
lm.revision = True
gn.new_session()
proto, same = HR.Prototype(), 0
wd = HR.world_of(11, "change", 3)
for i, (p_, _r, _q, v) in enumerate(wd["obs"]):
    n = wd["names"][i]
    gn.tell(HR.sentence_role(n))
    c = gn.ask(f"Is {n} calm?", detail=True)
    same += (c["conjecture"]["answer"] if c.get("conjecture") else None) == proto.predict() and c["answer"] == "unknown"
    gn.tell(HR.sentence_fact(n, v))
    proto.observe(p_, v)
check("integrated revision = prototype, strict unknown", same == HR.N_STEPS)
h = lm.hypotheses()
check("revised history kept", len(h) == 1 and len(h[0]["revised"]) == 1 and len(h[0]["revised"][0]["because_of"]) == 3)
gn.shutdown()
k = {"a": {"r"}, "b": {"r"}, "c": {"r"}, "d": {"r"}, "e": {"r"}}
hs = induce_revising(k, [("a", "q", True), ("b", "q", True), ("c", "q", True), ("d", "q", False), ("e", "q", False)], 0.3)
check("two contradictions: hesitating, not revised", hs[0]["polarity"] and hs[0]["hesitating"] == ["d", "e"] and hs[0]["revised"] == [])
# logbook 192: Dot's counter-example (found in PR 65, reproduced by Codex) and the two invariants
import revision_replay as RR                                      # noqa: E402
dot = [c == "Y" for c in "YYnYnnYnnYnnY"]
r = RR.check_sequence(RR.load_code("WORKTREE"), dot)
check("Dot: no sign change before an explicit retirement", r["flips"] == 0)
check("Dot: every retirement cites 3 consecutive contradictions", r["bad_retirements"] == 0 and not r["vanished"])
hs = induce_revising({f"p{i}": {"r"} for i in range(12)}, [(f"p{i}", "q", dot[i]) for i in range(12)], 0.3)
check("Dot, 12th: still 'every', support follows the epoch, sign held", hs[0]["polarity"] is True and hs[0]["revised"] == []
      and hs[0]["hesitating"] == ["p10", "p11"] and hs[0]["support"] == 5 and hs[0]["counter"] == 7)
hs = induce_revising({f"p{i}": {"r"} for i in range(13)}, [(f"p{i}", "q", dot[i]) for i in range(13)], 0.3)
check("Dot, 13th: the regularity came back, doubt cleared, no retirement", hs[0]["polarity"] is True and hs[0]["revised"] == []
      and hs[0]["hesitating"] == [])
seq = dot + [False, False, False]
hs = induce_revising({f"p{i}": {"r"} for i in range(16)}, [(f"p{i}", "q", seq[i]) for i in range(16)], 0.3)
check("retirement cites the 3 consecutive contradicting observations", hs[0]["polarity"] is False
      and hs[0]["revised"][0]["polarity"] is True and hs[0]["revised"][0]["because_of"] == ["p13", "p14", "p15"])
import itertools                                                  # noqa: E402
mod = RR.load_code("WORKTREE")
bad = sum((lambda r: r["flips"] + r["bad_retirements"])(RR.check_sequence(mod, list(v))) > 0
          for v in itertools.product([True, False], repeat=10))
check("every Y/n sequence of length 10: both invariants hold", bad == 0)
pp, _ = feed(dot[:12])
check("prototype = memory on Dot's case (sign held)", pp.predict() == "yes" and pp.history == [])
import revision_multirole as RMT                                  # noqa: E402
check("n°194 self-test of the M4 and M5 checks", RMT.selftest() == 0)
print("ALL OK" if not FAIL else f"FAIL {len(FAIL)}: {FAIL}")
sys.exit(1 if FAIL else 0)
