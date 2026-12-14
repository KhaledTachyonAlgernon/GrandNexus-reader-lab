"""
Logbook 238: regression tests of the premise selection (LivingMemory.premise_selection, experimental, off by default),
from the PR 87 review. Offline, 0 API call. Each test prints PASS or FAIL; the last line says whether all passed.

  python -W ignore tests_lab/test_premise_selection.py
"""
from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from grandnexus.cognition.living import LivingMemory          # noqa: E402
from grandnexus.nexus_logic import decide, parse              # noqa: E402
import memory_bench                                           # noqa: E402

RESULTS = []


def check(name: str, ok: bool, info: str = "") -> None:
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {info}")


def nx_memory(lines, selection=True):
    """One journal entry per program; a program may hold several statements (a list of lines)."""
    lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
    lm.premise_selection = selection
    lm.new_session()
    for prog in lines:
        text = "\n".join(prog) if isinstance(prog, list) else prog
        lm._store_program(text, text, parse(text))
    return lm


def full(lines, goal):
    flat = [l for p in lines for l in (p if isinstance(p, list) else [p])]
    return decide(parse("\n".join(flat + [f"? {goal}."])), use_knowledge=False).answer


def nx_ask(lm, goal):
    ans, _n, g, lines = lm.mem.decide_goal(parse(f"? {goal}."), detail=True)
    return ans, lm.mem.last_selection, g, lines


# ---- C1: Dot's counterexample, an out-of-fragment rule in a component independent of the question
DOT = ["pilot(ada).", "loves(bob, carol).", "calm(bob).", "loves(V, W) => not calm(V)."]
ans, sel, _g, _l = nx_ask(nx_memory(DOT), "pilot(ada)")
check("C1 Dot's counterexample: contradictory = full engine", ans == "contradictory" == full(DOT, "pilot(ada)"),
      f"{ans} / full {full(DOT, 'pilot(ada)')} route {sel['route']} witness {sel['witness_kind']}")
check("C1 the exhaustive path is labelled and counted",
      sel["route"] == "contradiction_exhaustive" and sel["witness_kind"] == "exhaustive"
      and sel["forwarded"] == sel["corpus"] == 4 and sel["forwarded"] <= sel["examined"] <= sel["visits"], str(sel))
ans, sel, _g, _l = nx_ask(nx_memory(DOT[:3]), "pilot(ada)")
check("C1 without the last rule: yes = full engine", ans == "yes" == full(DOT[:3], "pilot(ada)"), f"route {sel['route']}")
ORDER = [DOT[3], DOT[0], DOT[1], DOT[2]]               # the rule told first: the later facts trigger the check
ans, sel, _g, _l = nx_ask(nx_memory(ORDER), "pilot(ada)")
check("C1 rule told first: contradictory", ans == "contradictory", sel["route"])
lm = nx_memory(DOT, selection=False)
lm.premise_selection = True                            # index built lazily after the tellings
ans, sel, _g, _l = nx_ask(lm, "pilot(ada)")
check("C1 index built after the tellings: contradictory", ans == "contradictory", sel["route"])
ans, sel, _g, _l = nx_ask(nx_memory(DOT + ["loves(V, W) & pilot(V) => happy(V)."]), "pilot(ada)")
check("C1 a second out-of-fragment rule: still contradictory", ans == "contradictory", sel["route"])
CONS = ["pilot(ada).", "loves(bob, carol).", "loves(V, W) => not calm(V)."]
ans, sel, _g, _l = nx_ask(nx_memory(CONS), "pilot(ada)")
check("C1 consistent memory with an out-of-fragment rule: yes, nothing extra forwarded",
      ans == "yes" == full(CONS, "pilot(ada)") and sel["route"] == "selection" and sel["forwarded"] == 1, str(sel))

# grammar reader: a contradiction between binary facts, away from the question
lm = LivingMemory(reader="grammar")
lm.premise_selection = True
for t in ("Ada is a pilot.", "Bob likes Carol.", "Bob does not like Carol."):
    lm.tell(t)
d = lm.ask("Is Ada a pilot?", detail=True)
check("C1 grammar: separate binary contradiction -> contradictory", d["answer"] == "contradictory",
      f"route {d['selection']['route']} witness {d['selection']['witness']}")

# ---- C2: counting, a contradiction witness is examined and visited
GL = ["pilot(ada).", "pilot(V) => flyer(V).", "far(robin).", "not far(robin)."]
ans, sel, _g, _l = nx_ask(nx_memory(GL), "flyer(ada)")
check("C2 witness counted: forwarded <= examined <= visits",
      ans == "contradictory" and sel["witness"] == 2 and sel["forwarded"] == 4
      and sel["forwarded"] <= sel["examined"] <= sel["visits"], str(sel))

# ---- C3: provenance; one journal entry holds two premises, only one is used
ENTRIES = [["bird(ada).", "pilot(ada)."], "bird(V) => flyer(V)."]
lm = nx_memory(ENTRIES)
ans, sel, goal, lines = nx_ask(lm, "flyer(ada)")
used = lm._used_lines(lines, goal)[0]
sup, _ok = lm._support_of_lines(lines, goal, ans)
good = memory_bench.check_answer(lm, {"goal": goal, "answer": ans, "support": sup, "support_lines": used})
check("C3 true answer passes the exact check", good["pass"] and "pilot(ada)." not in used, str(good))
fake = {"goal": goal, "answer": "yes", "support": sup, "support_lines": ["bird(V) => flyer(V)."]}   # bird(ada) uncited
strict = memory_bench.check_answer(lm, fake)


def whole_entry(lm, d):
    """The n°237 checker: every statement of every cited journal entry."""
    cited = {u["journal"] for u in d["support"]}
    from grandnexus.memory.living import _line_key
    kept = [l for l, _x in lm.mem.statements
            if any(lm.sources[s]["journal"] in cited for s, _q in lm.mem.line_src.get(_line_key(l), []))]
    return decide(parse("\n".join(kept + [f"? {d['goal']}."]), require_anchor=False), use_knowledge=False).answer == d["answer"]


check("C3 an uncited premise of a cited entry is not reintroduced (exact check fails, whole-entry check passed)",
      not strict["pass"] and whole_entry(lm, fake), f"exact {strict['replay']}, whole entry passes {whole_entry(lm, fake)}")
fake2 = {"goal": goal, "answer": "yes", "support": [u for u in sup if "=>" in u["sentence"]], "support_lines": used}
check("C3 cited sentences must equal the provenance of the used premises", not memory_bench.check_answer(lm, fake2)["pass"])

# ---- logbook 240 (P1-P3): exact citation triples and grammar polarity; deliberately faulty controls
import copy                                                   # noqa: E402
from dataclasses import replace as _replace                   # noqa: E402


def faulty_controls(label, lm, d):
    """d: a true detailed answer through the selection. Each altered copy must be rejected by check_answer."""
    check(f"P1 {label}: the true answer passes", memory_bench.check_answer(lm, d)["pass"], d["answer"])
    sup = d["support"]
    other = [k for k, e in enumerate(lm.journal) if e[0] in ("tell", "program") and k not in {u["journal"] for u in sup}]
    muts = {
        "wrong session": [dict(sup[0], session=sup[0]["session"] + 1)] + sup[1:],
        "wrong journal position": [dict(sup[0], journal=other[0])] + sup[1:],
        "altered sentence": [dict(sup[0], sentence=sup[0]["sentence"].replace(".", "!"))] + sup[1:],
        "extra citation": sup + [{"session": memory_bench.journal_session(lm, other[0]), "journal": other[0],
                                  "sentence": lm.journal[other[0]][1]}],
        "missing citation": sup[1:],
        "duplicated citation": sup + sup[:1],
    }
    for name, s2 in muts.items():
        bad = dict(d, support=s2)
        check(f"P3 {label}: {name} detected", not memory_bench.check_answer(lm, bad)["pass"])


TELL = [("Ada is a pilot.", 0), ("Bob is a baker.", 0), ("Every pilot is a flyer.", 1), ("No baker is a flyer.", 2)]
lm = LivingMemory(reader="grammar")
lm.premise_selection = True
for t, ses in TELL:
    lm.tell(t, session=ses)
d = lm.ask("Is Ada a flyer?", detail=True)
check("P1 grammar: citations carry the journal's own session", d["answer"] == "yes" and
      all(u["session"] == memory_bench.journal_session(lm, u["journal"]) for u in d["support"]), str(d["support"]))
faulty_controls("grammar", lm, d)

# P2: the stored universal rule with its polarity flipped (told 'Every pilot is a flyer', stored 'No pilot is a flyer')
k = next(i for i, it in enumerate(lm.lab.items) if it[0] == "univ" and it[1] == "pilot")
it = lm.lab.items[k]
lm.lab.items[k] = (*it[:3], _replace(it[3], negated=not it[3].negated))
lm.lab.pindex = None                                          # rebuilt from the altered store
d2 = lm.ask("Is Ada a flyer?", detail=True)
r = memory_bench.check_answer(lm, d2)
ex = lm.extractor.extract(lm.journal[lm.sources[lm.lab.src[k][0]]["journal"]][1])
old_ok = lm.lab.items[k][:3] in [("univ", u["category"], u["clause"].obj) for u in ex.universals]
check("P2/P3 grammar: flipped rule polarity detected (the n°239 key without polarity accepted it)",
      d2["answer"] == "no" and not r["pass"] and r["provenance_bad"] and old_ok, f"{d2['answer']} {r['provenance_bad']}")

NXT = [["pilot(ada)."], ["baker(bob)."], ["pilot(V) => flyer(V)."]]
lm = nx_memory(NXT)
lm.new_session()
lm._store_program("baker(V) => not flyer(V).", "baker(V) => not flyer(V).", parse("baker(V) => not flyer(V)."))
ans, sel, goal, lines = nx_ask(lm, "flyer(ada)")
sup, _ok = lm._support_of_lines(lines, goal, ans)
faulty_controls("NX", lm, {"goal": goal, "answer": ans, "support": sup, "support_lines": lm._used_lines(lines, goal)[0]})

# ---- option OFF: nothing built, output unchanged
lm = nx_memory(DOT, selection=False)
ans, _n, _g, _l = lm.mem.decide_goal(parse("? pilot(ada)."), detail=True)
check("OFF: no index built, no selection counters", lm.mem.pindex is None and lm.mem.last_selection is None, ans)

print(("PASS" if all(RESULTS) else "FAIL") + f": {sum(RESULTS)}/{len(RESULTS)} premise-selection regression tests")
sys.exit(0 if all(RESULTS) else 1)
