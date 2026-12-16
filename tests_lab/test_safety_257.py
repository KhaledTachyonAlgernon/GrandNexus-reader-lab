"""
Logbook 257: targeted safety controls after Codex's audits of fbb11ff (premise selection, experimental, off by default).
Offline, 0 API call. Each test prints PASS or FAIL; the last line says whether all passed.

  python -W ignore tests_lab/test_safety_257.py

K1  S0g: a premise stored without passing through the index makes a contradiction far from a question that has a short
    local proof: the full route must forward the memory's whole store (not the index's keys) and answer as FULL.
K2  an interrupted index construction installs no partial index.
K3  typical_ constants (the engine merges typical_x with x): no masked contradiction, same verdict whatever the history.
K5  C6 on NX with the SAME lowered cap before and after the retract.
Positive controls K1, K2, K3 must FAIL on fbb11ff (functional reason: a 'yes' where FULL says 'contradictory', a partial
index kept, a lost answer). The engine's fact limit is lowered INSIDE this file only.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests_lab"))

src = (ROOT / "tests_lab" / "test_step3_grouped.py").read_text(encoding="utf-8")
exec(compile(src.split("# ================================================================== option wiring")[0],  # helpers
             str(ROOT / "tests_lab" / "test_step3_grouped.py"), "exec"))

from grandnexus.memory import living as ML                    # noqa: E402
from grandnexus.memory.living import verdict                  # noqa: E402

RESULTS.clear()
MODES = ("per_write", "grouped")

# ================================================================== K1: S0g fallback reads the whole store
for mode in MODES:
    lm = nx(["medic(paul).", "medic(X) => graduate(X).", "calm(bob)."], mode=mode)
    line = "not calm(bob)."
    held, lm.mem.pindex = lm.mem.pindex, None                         # told normally (with its source) while the
    lm._store_program(line, line, parse(line))                         # index is detached: the index never sees it
    lm.mem.pindex = held
    full = full_nx(lines_of(lm), "graduate(paul)")
    a, st, d = nx_ask(lm, "graduate(paul)")
    _a, _n, _g, sent = lm.mem.decide_goal(parse("? graduate(paul)."), detail=True)
    ck = memory_bench.check_answer(lm, d)
    check(f"K1 NX {mode}: desync -> answer = FULL (contradictory), the unseen premise is forwarded",
          a == full == "contradictory" and line in sent and len(set(sent)) == len(set(lines_of(lm)))
          and st.get("route") == "fallback_undetermined", f"answer {a} FULL {full} forwarded {len(sent)} route {st.get('route')}")
    check(f"K1 NX {mode}: citations / provenance of the contradictory answer pass check_answer", ck["pass"], str(ck))
for mode in MODES:
    lg = gram(["Paul is a medic.", "Every medic is a graduate.", "Bob is a swimmer."], mode=mode)
    held, lg.lab.pindex = lg.lab.pindex, None                         # told normally while the index is detached
    lg.tell("Bob is not a swimmer.")
    lg.lab.pindex = held
    d = lg.ask("Is Paul a graduate?", detail=True)
    full = verdict(list(lg.lab.items), "is(paul,graduate)")
    sel = d.get("selection") or {}
    ck = memory_bench.check_answer(lg, d)
    check(f"K1 grammar {mode}: desync -> answer = FULL (contradictory), every item forwarded, check_answer passes",
          d["answer"] == full == "contradictory" and sel.get("forwarded") == len(lg.lab.items)
          and sel.get("route") == "fallback_undetermined" and ck["pass"],
          f"answer {d['answer']} FULL {full} forwarded {sel.get('forwarded')} check {ck['pass']}")

# ================================================================== K2: interrupted construction
for mode in MODES:
    lm = nx(NXC + ["calm(bob).", "not calm(bob)."], mode=mode, build=False)
    orig, calls = ML.PremiseIndex.add_fact, []

    def boom(self, key, lit):
        calls.append(key)
        if len(calls) == 2:
            raise RuntimeError("interrupted")
        return orig(self, key, lit)
    ML.PremiseIndex.add_fact = boom
    try:
        lm.mem.premise_index()
        raised = False
    except RuntimeError:
        raised = True
    finally:
        ML.PremiseIndex.add_fact = orig
    left = lm.mem.pindex
    a, st, _d = nx_ask(lm, "flyer(ada)")
    check(f"K2 NX {mode}: an interrupted construction installs no index; the next question rebuilds and = FULL",
          raised and left is None and a == full_nx(lines_of(lm), "flyer(ada)") == "contradictory"
          and idx(lm).synced == len(lm.mem.statements), f"left {type(left).__name__} answer {a}")
for mode in MODES:
    lg = gram(["Ada is a pilot.", "Every pilot is a flyer.", "Ada is not a flyer."], mode=mode, build=False)
    orig, calls = ML.PremiseIndex.add_fact, []

    def boom(self, key, lit):
        calls.append(key)
        if len(calls) == 2:
            raise RuntimeError("interrupted")
        return orig(self, key, lit)
    ML.PremiseIndex.add_fact = boom
    try:
        lg.lab.premise_index()
    except RuntimeError:
        pass
    finally:
        ML.PremiseIndex.add_fact = orig
    left = lg.lab.pindex
    d = lg.ask("Is Ada a flyer?", detail=True)
    check(f"K2 grammar {mode}: an interrupted construction installs no index; next question = FULL",
          left is None and d["answer"] == verdict(list(lg.lab.items), "is(ada,flyer)") == "contradictory",
          f"left {type(left).__name__} answer {d['answer']}")

# ================================================================== K3: typical_ constants (engine merges typical_x / x)
def history(mode, first, then):
    """Answers to '? pilot(ada).' before any rebuild, after an unrelated retract (rebuild), after save + reload."""
    lm = nx(first + ["calm(eve)."], mode=mode)
    lm.mem.add_program(parse(then, require_anchor=False))             # ordinary write after the index is built
    lm.journal.append(["program", then, then])
    out = [nx_ask(lm, "pilot(ada)")]
    nx_retract(lm, "calm(eve).")
    out.append(nx_ask(lm, "pilot(ada)"))
    p = pathlib.Path(tempfile.mkdtemp()) / "m.json"
    lm.save(p)
    lm2 = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
    lm2.premise_selection, lm2.premise_rebuild = True, mode
    lm2.load(p)
    lm2.mem.premise_index()
    out.append(nx_ask(lm2, "pilot(ada)"))
    return lm2, [(a, st.get("route")) for a, st, _d in out]


for mode in MODES:
    for label, first, then in (("typical_ first", ["pilot(ada).", "swimmer(typical_zoe)."], "not swimmer(zoe)."),
                               ("typical_ last", ["pilot(ada).", "not swimmer(zoe)."], "swimmer(typical_zoe).")):
        lm, hist = history(mode, first, then)
        full = full_nx(lines_of(lm), "pilot(ada)")
        check(f"K3 NX {mode} {label}: '? pilot(ada).' = FULL before / after rebuild / after reload (history-free)",
              full == "contradictory" and all(a == full for a, _r in hist), f"FULL {full} answers {hist}")
        for q in ("swimmer(zoe)", "swimmer(typical_zoe)"):
            a, st, d = nx_ask(lm, q)
            check(f"K3 NX {mode} {label}: question on the merged individual '{q}' = FULL",
                  a == full_nx(lines_of(lm), q), f"{a} vs {full_nx(lines_of(lm), q)} route {st.get('route')}")
    lm = nx(["pilot(ada).", "swimmer(typical_zoe)."], mode=mode)
    a, st, _d = nx_ask(lm, "swimmer(zoe)")
    check(f"K3 NX {mode}: consistent memory, '? swimmer(zoe).' = FULL (yes), route labelled",
          a == full_nx(lines_of(lm), "swimmer(zoe)") == "yes" and st.get("route") == "fallback_constant_merge"
          and idx(lm).state == "consistent_verified", f"{a} route {st.get('route')}")
    lg = gram(["Ada is a pilot."], mode=mode)
    lg.lab.add(("fact", "is(typical_zoe,swimmer)"))
    lg.lab.add(("fact", "not is(zoe,swimmer)"))
    d = lg.ask("Is Ada a pilot?", detail=True)
    full = verdict(list(lg.lab.items), "is(ada,pilot)")
    check(f"K3 grammar {mode}: typical_ constant at index level -> answer = FULL",
          d["answer"] == full and full == "contradictory", f"{d['answer']} vs FULL {full}")

# ================================================================== K5: C6 with the same cap before and after the retract
NXQ2 = NXQ + ["pilot(X) => r1(X).", "r1(X) => r2(X).", "r2(X) => r3(X).", "r3(X) => r4(X).", "r4(X) => not cook(X)."]
for mode in MODES:
    with cap(5):
        lm = nx(NXQ2, mode=mode)
        s0 = idx(lm).state
        nx_retract(lm, "r4(X) => not cook(X).")
        s1 = idx(lm).state
    a, st, _d = nx_ask(lm, "pilot(ann)")
    check(f"K5 NX {mode}: same cap (5) before and after: undetermined -> consistent_verified, caused by the retract",
          s0 == "undetermined" and s1 == "consistent_verified" and a == "yes" and st.get("route") == "selection",
          f"{s0} -> {s1}, then {a} {st.get('route')}")
with cap(5):
    lm = nx(NXQ, mode="grouped")
check("K5 positive control: without the retracted chain the same cap is enough", idx(lm).state == "consistent_verified")

print(("PASS" if all(RESULTS) else "FAIL") + f": {sum(RESULTS)}/{len(RESULTS)} logbook-257 safety controls")
