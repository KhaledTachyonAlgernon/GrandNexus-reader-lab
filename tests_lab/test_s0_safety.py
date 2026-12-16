"""
Logbook 249-250 (S0): the three-state consistency registry of the premise selection (LivingMemory.premise_selection,
experimental, off by default). Offline, 0 API call. Each test prints PASS or FAIL; the last line says whether all
passed.

  python -W ignore tests_lab/test_s0_safety.py

The engine's fact limit is lowered INSIDE this file only (the default argument of nexus_logic's Engine, restored after
each use); the production cap (50,000) is not changed.

Positive controls (must FAIL on the code of b8db8b7, before S0): S0a, S0b, S0d-overflow, S0e, S0g.
Negative / non-regression controls (must pass before and after): S0c, S0f (other files).
"""
from __future__ import annotations

import contextlib
import pathlib
import sys
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grandnexus.cognition.living import LivingMemory          # noqa: E402
from grandnexus.nexus_logic import decide, parse              # noqa: E402
from grandnexus.nexus_logic import core                       # noqa: E402

RESULTS = []


def check(name: str, ok: bool, info: str = "") -> None:
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {info}")


@contextlib.contextmanager
def cap(n: int):
    """The engine's fact limit set to n for the duration (test only)."""
    d = core.Engine.__init__.__defaults__
    i = core.Engine.__init__.__code__.co_varnames[1:core.Engine.__init__.__code__.co_argcount].index("max_facts") \
        - (core.Engine.__init__.__code__.co_argcount - 1 - len(d))
    core.Engine.__init__.__defaults__ = d[:i] + (n,) + d[i + 1:]
    try:
        yield
    finally:
        core.Engine.__init__.__defaults__ = d


def state(index) -> str:
    return getattr(index, "state", "no_registry_state")


def grammar(texts, selection=True):
    lm = LivingMemory(reader="grammar")
    lm.premise_selection = selection
    for k, t in enumerate(texts):
        lm.tell(t)
        if k == 0 and selection:
            lm.lab.premise_index()              # index built at once: every later write is checked as it is told
    return lm


def nx_memory(lines, selection=True):
    lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
    lm.premise_selection = selection
    lm.new_session()
    for k, text in enumerate(lines):
        lm._store_program(text, text, parse(text))
        if k == 0 and selection:
            lm.mem.premise_index()              # index built at once: every later write is checked as it is told
    return lm


def nx_ask(lm, goal):
    ans, _n, _g, _lines = lm.mem.decide_goal(parse(f"? {goal}."), detail=True)
    return ans, lm.mem.last_selection or {}


def full(lines, goal):
    return decide(parse("\n".join(lines + [f"? {goal}."])), use_knowledge=False).answer


# A memory whose write checks need the engine (a 'No' rule makes the closure not trivially satisfiable)
G = ["Ada is a pilot.", "Every pilot is a flyer.", "No flyer is a swimmer."]
NXC = ["pilot(ada).", "pilot(X) => flyer(X).", "flyer(X) => not swimmer(X)."]      # NX, closure path
NXX = ["pilot(ada).", "loves(bob, carol).", "loves(V, W) => not calm(V)."]           # NX, exhaustive path (consistent)
DOT = ["pilot(ada).", "loves(bob, carol).", "calm(bob).", "loves(V, W) => not calm(V)."]   # contradictory, far away

# ---- S0a: a failing engine (every check is incomplete)
lm = grammar(G[:1])
idx = lm.lab.premise_index()
idx.check = lambda keys, lit: "undetermined"
for t in G[1:]:
    lm.tell(t)
d = lm.ask("Is Ada a flyer?", detail=True)
sel = d.get("selection") or {}
check("S0a grammar: failing checks -> undetermined, full route, no selection verdict",
      state(idx) == "undetermined" and sel.get("route") == "fallback_undetermined"
      and sel.get("forwarded") == sel.get("corpus"), f"state {state(idx)} route {sel.get('route')} answer {d['answer']}")
check("S0a grammar: the fallback is counted", idx.write.get("undetermined_checks", 0) >= 1, str(idx.write))
idx.check = lm.lab._check_state if hasattr(lm.lab, "_check_state") else lm.lab._inconsistent
lm.tell("Bea is a pilot.")
check("S0g grammar: an incomplete check is not cleared by a later write", state(idx) == "undetermined", state(idx))

lm = nx_memory(NXC[:1])
idx = lm.mem.premise_index()
idx.check = lambda keys, lit: "undetermined"
for t in NXC[1:]:
    lm._store_program(t, t, parse(t))
ans, sel = nx_ask(lm, "flyer(ada)")
check("S0a NX: failing checks -> undetermined, full route",
      state(idx) == "undetermined" and sel.get("route") == "fallback_undetermined" and ans == full(NXC, "flyer(ada)"),
      f"state {state(idx)} route {sel.get('route')} answer {ans}")

# ---- S0b: a short-proof question while the global check is at the cap (cap lowered during the writes only)
with cap(2):
    lm = grammar(G)
d = lm.ask("Is Ada a flyer?", detail=True)
sel = d.get("selection") or {}
check("S0b grammar closure path: no selection verdict, answer of the full route",
      sel.get("route") == "fallback_undetermined" and d["answer"] == "yes" and state(lm.lab.pindex) == "undetermined",
      f"route {sel.get('route')} answer {d['answer']} state {state(lm.lab.pindex)}")
with cap(2):
    lm = grammar(G)
    d = lm.ask("Is Ada a flyer?", detail=True)            # the full route overflows too
check("S0b grammar: full route at the cap too -> unknown + resource_limit",
      d["answer"] == "unknown" and d.get("unknown_reason") == "resource_limit"
      and (d.get("selection") or {}).get("route") == "fallback_undetermined",
      f"answer {d['answer']} reason {d.get('unknown_reason')} route {(d.get('selection') or {}).get('route')}")

with cap(2):
    lm = nx_memory(NXC)
ans, sel = nx_ask(lm, "flyer(ada)")
check("S0b NX closure path: no selection verdict, answer of the full route",
      sel.get("route") == "fallback_undetermined" and ans == "yes", f"route {sel.get('route')} answer {ans}")
with cap(2):
    lm = nx_memory(NXX)
ans, sel = nx_ask(lm, "pilot(ada)")
check("S0b NX exhaustive path: no selection verdict, answer of the full route",
      sel.get("route") == "fallback_undetermined" and ans == "yes"
      and "exhaustive_check_incomplete" in sel.get("undetermined_reasons", []),
      f"route {sel.get('route')} answer {ans} reasons {sel.get('undetermined_reasons')}")
with cap(2):
    lm = nx_memory(NXX)
    d = lm.ask("Is ada a pilot?", detail=True)             # final answer of the reader (template route, 0 call)
check("S0b NX: resource_limit reaches the final detailed answer",
      d["answer"] == "unknown" and d.get("unknown_reason") == "resource_limit",
      f"answer {d['answer']} reason {d.get('unknown_reason')} route {d.get('route')}")

# ---- S0c: negative control, a legitimate unknown without overflow
lm = grammar(G)
d = lm.ask("Is Ada a singer?", detail=True)
st = state(lm.lab.pindex)
check("S0c grammar: logical unknown, no resource_limit, consistent_verified (or no registry before S0)",
      d["answer"] == "unknown" and "unknown_reason" not in d and st in ("consistent_verified", "no_registry_state")
      and (d.get("selection") or {}).get("route") == "selection", f"answer {d['answer']} state {st}")
lm = nx_memory(NXX)
d = lm.ask("Is ada a singer?", detail=True)
check("S0c NX: logical unknown, no resource_limit",
      d["answer"] == "unknown" and "unknown_reason" not in d, f"answer {d['answer']} {d.get('unknown_reason')}")
lm = nx_memory(NXC)
ans, sel = nx_ask(lm, "flyer(ada)")
check("S0c NX: consistent memory without overflow keeps the selection route",
      ans == "yes" and sel.get("route") == "selection" and sel.get("registry_state", "consistent_verified")
      == "consistent_verified", f"{ans} {sel.get('route')}")

# ---- S0d: overflow, then a retraction that makes the memory checkable again (grammar retract replays the journal)
CHAIN = ["Ada is a pilot.", "Every pilot is a flyer.", "Every flyer is a sailor.", "Every sailor is a rider.",
         "Every rider is a singer.", "Every singer is a dancer.", "No dancer is a swimmer."]
with cap(5):
    lm = grammar(CHAIN)
    before = state(lm.lab.premise_index())
    lm.retract("No dancer is a swimmer.")
    after = state(lm.lab.premise_index())
check("S0d overflow detected before the retraction", before == "undetermined", before)
check("S0d after the retraction and rebuild: consistent_verified again", after == "consistent_verified", after)
d = lm.ask("Is Ada a pilot?", detail=True)
check("S0d the selection route is back", (d.get("selection") or {}).get("route") == "selection" and d["answer"] == "yes",
      f"{(d.get('selection') or {}).get('route')} {d['answer']}")

# ---- S0e: a contradiction far from the question, with the global check at the cap
with cap(3):
    lm = nx_memory(DOT)
ans, sel = nx_ask(lm, "pilot(ada)")
check("S0e NX: never a yes presented as consistent (undetermined route -> the full engine says contradictory)",
      ans == "contradictory" == full(DOT, "pilot(ada)") and sel.get("route") == "fallback_undetermined",
      f"answer {ans} route {sel.get('route')}")

# ---- S0g: the verified state is the state of the current memory
lm = grammar(G)
lm.lab.premise_index()
lm.lab.items.append(("fact", "is(ada,swimmer)"))           # stored without passing through the index
lm.lab.src.append(None)
d = lm.ask("Is Ada a flyer?", detail=True)
sel = d.get("selection") or {}
check("S0g grammar: a premise the index has not seen -> undetermined, full route",
      sel.get("route") == "fallback_undetermined" and "index_out_of_sync" in sel.get("undetermined_reasons", []),
      f"route {sel.get('route')} reasons {sel.get('undetermined_reasons')}")
lm = nx_memory(NXC)
lm.mem.premise_index()
lm.mem.statements.append(("swimmer(ada).", parse("swimmer(ada).").facts[0][0]))
ans, sel = nx_ask(lm, "flyer(ada)")
check("S0g NX: a statement the index has not seen -> undetermined, full route",
      sel.get("route") == "fallback_undetermined", f"route {sel.get('route')}")

# ---- production cap untouched
check("production fact limit unchanged (50,000)",
      core.Engine.__init__.__defaults__[core.Engine.__init__.__code__.co_varnames[1:core.Engine.__init__.__code__.co_argcount]
                                        .index("max_facts") - (core.Engine.__init__.__code__.co_argcount - 1
                                                               - len(core.Engine.__init__.__defaults__))] == 50_000)

n = sum(RESULTS)
print(f"{'PASS' if all(RESULTS) else 'FAIL'}: {n}/{len(RESULTS)} S0 safety tests")
sys.exit(0 if all(RESULTS) else 1)
