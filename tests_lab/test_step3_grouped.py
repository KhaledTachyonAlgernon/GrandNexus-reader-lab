"""
Logbook 254 (step 3): the grouped rebuild of the premise index (LivingMemory.premise_rebuild = "grouped", opt-in; the
default "per_write" is unchanged). Offline, 0 API call, seeds 5 and 11 only. Each test prints PASS or FAIL; the last
line says whether all passed.

  python -W ignore tests_lab/test_step3_grouped.py            # every test
  python -W ignore tests_lab/test_step3_grouped.py --quick    # V1 equivalence on fewer sequences

G2 registry states during / after the rebuild and at the cap; G3 coverage of the final check; G4 (V1) differential
equivalence grouped = per_write = the engine on every active premise; G7 controls C1-C6 applicable to a rebuild and
Khaled's targeted control (a retract of a witness premise that changes the verdict).
The engine's fact limit is lowered INSIDE this file only (restored after each use).
"""
from __future__ import annotations

import contextlib
import pathlib
import random
import sys
import tempfile
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from grandnexus.cognition.living import LivingMemory          # noqa: E402
from grandnexus.memory import living as ML                    # noqa: E402
from grandnexus.nexus_logic import core, decide, parse        # noqa: E402
import memory_bench                                           # noqa: E402

RESULTS = []
QUICK = "--quick" in sys.argv


def check(name: str, ok: bool, info: str = "") -> None:
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {info}")


@contextlib.contextmanager
def cap(n: int):
    d = core.Engine.__init__.__defaults__
    i = core.Engine.__init__.__code__.co_varnames[1:core.Engine.__init__.__code__.co_argcount].index("max_facts") \
        - (core.Engine.__init__.__code__.co_argcount - 1 - len(d))
    core.Engine.__init__.__defaults__ = d[:i] + (n,) + d[i + 1:]
    try:
        yield
    finally:
        core.Engine.__init__.__defaults__ = d


def nx(lines, mode="grouped", build=True, repair=1):
    lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False), repair=repair)
    lm.premise_selection, lm.premise_rebuild = True, mode
    lm.new_session()
    for t in lines:
        lm._store_program(t, t, parse(t, require_anchor=False))
    if build:
        lm.mem.premise_index()
    return lm


def nx_retract(lm, line, k=0):
    """NX has no retract (logbook 149): the journal replayed without the k-th remaining occurrence of the line."""
    occ = [j for j, e in enumerate(lm.journal) if e[0] == "program" and e[2] == line]
    kept = [e for j, e in enumerate(lm.journal) if j != occ[k]]
    lm._replay(kept)
    lm.mem.premise_index()


def gram(texts, mode="grouped", build=True):
    lm = LivingMemory(reader="grammar")
    lm.premise_selection, lm.premise_rebuild = True, mode
    for t in texts:
        lm.tell(t)
    if build:
        lm.lab.premise_index()
    return lm


def nx_ask(lm, goal):
    ans, _n, g, lines = lm.mem.decide_goal(parse(f"? {goal}."), detail=True)
    sup, _ok = lm._support_of_lines(lines, g, ans)
    d = {"goal": g, "answer": ans, "support": sup, "support_lines": lm._used_lines(lines, g)[0]}
    return ans, lm.mem.last_selection or {}, d


def full_nx(lines, goal="zz_probe(zz_fresh_individual)"):
    return decide(parse("\n".join(list(lines) + [f"? {goal}."]), require_anchor=False), use_knowledge=False).answer


def lines_of(lm):
    return [l for l, _x in lm.mem.statements]


def idx(lm):
    return lm.lab.pindex if lm.reader == "grammar" else lm.mem.pindex


G = ["Ada is a pilot.", "Every pilot is a flyer.", "No flyer is a swimmer."]
NXC = ["pilot(ada).", "pilot(X) => flyer(X).", "flyer(X) => not swimmer(X)."]
# satisfiable, no pure literal and not trivially satisfiable: the final check needs the engine
GQ = ["Ann is a pilot.", "No pilot is a cook.", "Every cook is a diver.", "Every diver is a cook.", "Ann is not a cook."]
NXQ = ["pilot(ann).", "pilot(X) => not cook(X).", "cook(X) => diver(X).", "diver(X) => cook(X).", "not cook(ann)."]
DOT = ["pilot(ada).", "loves(bob, carol).", "calm(bob).", "loves(V, W) => not calm(V)."]

# ================================================================== option wiring and default
lm = nx(NXC, mode="per_write")
check("default: LivingMemory.premise_rebuild is per_write", LivingMemory(reader="grammar").premise_rebuild == "per_write"
      and ML.Memory.rebuild == "per_write" and ML.Structured.rebuild == "per_write")
check("per_write: no final check recorded (unchanged path)", idx(lm).final is None and not idx(lm).rebuilding)
try:
    bad = nx(NXC[:1], mode="grouped", build=False)
    bad.premise_rebuild = "other"
    bad.mem.premise_index()
    check("unknown rebuild mode refused", False)
except ValueError:
    check("unknown rebuild mode refused", True)

# ================================================================== G2: registry during and after the rebuild
seen = []
orig = ML.PremiseIndex.final_check


def spy(self):
    keys, route, st = self.select("ada", "flyer")
    seen.append((self.state, route, [r for _k, r in self.undetermined]))
    return orig(self)


ML.PremiseIndex.final_check = spy
try:
    lm = nx(NXC)
    lg = gram(G)
finally:
    ML.PremiseIndex.final_check = orig
check("G2 NX: undetermined during the rebuild, a selection then takes the full route",
      seen[0][0] == "undetermined" and seen[0][1] == "fallback_undetermined" and "rebuild_in_progress" in seen[0][2], str(seen[0]))
check("G2 grammar: undetermined during the rebuild, full route", seen[1][0] == "undetermined"
      and seen[1][1] == "fallback_undetermined", str(seen[1]))
check("G2 NX: consistent_verified only after the final check, rebuild_in_progress removed",
      idx(lm).state == "consistent_verified" and idx(lm).final["route"] == "closure"
      and not idx(lm).undetermined and not idx(lm).rebuilding, str(idx(lm).final))
check("G2 grammar: consistent_verified after the final check", idx(lg).state == "consistent_verified", str(idx(lg).final))
ans, st, _d = nx_ask(lm, "flyer(ada)")
check("G2 NX: selection answers after the final check", ans == "yes" and st["route"] == "selection", str(st.get("route")))

# at the cap: closure route (both readers) and exhaustive route (NX)
with cap(1):
    lm = nx(NXQ)
    lg = gram(GQ)
    lx = nx(DOT[:2] + DOT[3:])                              # out-of-fragment rule, consistent
check("G2 NX closure route at the cap: undetermined kept, nothing certified",
      idx(lm).state == "undetermined" and ("closure_check_incomplete" in [r for _k, r in idx(lm).undetermined]),
      str(idx(lm).undetermined))
check("G2 grammar closure route at the cap: undetermined kept", idx(lg).state == "undetermined", str(idx(lg).undetermined))
check("G2 NX exhaustive route at the cap: undetermined kept, route labelled",
      idx(lx).state == "undetermined" and idx(lx).final["route"] == "exhaustive_fallback"
      and idx(lx).final["reason"] == "out_of_fragment"
      and "exhaustive_check_incomplete" in [r for _k, r in idx(lx).undetermined], str(idx(lx).final))
check("G2 the uncapped final check of these memories needs the engine (positive control)",
      nx(NXQ).mem.pindex.final["engine_checks"] > 0 and gram(GQ).lab.pindex.final["engine_checks"] > 0
      and nx(NXQ).mem.pindex.state == gram(GQ).lab.pindex.state == "consistent_verified")
ans, st, _d = nx_ask(lm, "pilot(ann)")
check("G2 NX: after the capped rebuild a question takes fallback_undetermined", st.get("route") == "fallback_undetermined"
      and st.get("registry_state") == "undetermined", str(st.get("route")))
lm.mem.add_program(parse("calm(ada).", require_anchor=False))
check("G2 NX: a later write does not clear the incomplete final check", idx(lm).state == "undetermined")

# ================================================================== G3: coverage of the final check
cases = {
    "another individual": ["pilot(ada).", "flyer(bob).", "swimmer(bob).", "flyer(X) => not swimmer(X)."],
    "rules alone: equivalence with the reference engine only, not logical detection (n°257)": ["pilot(ada).", "not b(X) => c(X).", "c(X) => b(X).", "b(X) => d(X).",
                                       "b(X) => not d(X)."],
    "binary facts": ["pilot(ada).", "loves(bob, carol).", "not loves(bob, carol)."],
    "out-of-fragment rule (Dot)": DOT,
    "typical_ constant": ["pilot(ada).", "flyer(typical_bird).", "bird(tweety).", "not flyer(tweety)."],
}
for name, L in cases.items():
    a = nx(L)
    b = nx(L, mode="per_write")
    full = full_nx(L)
    ans, st, d = nx_ask(a, "pilot(ada)")
    check(f"G3 {name}: grouped = per_write = engine on everything", (idx(a).state == "contradiction_established")
          == (idx(b).state == "contradiction_established") == (full == "contradictory")
          and ans == full_nx(L, "pilot(ada)"), f"{idx(a).state} / {idx(b).state} / {full} / ans {ans} "
                                               f"route {idx(a).final['route']} {idx(a).final['reason']}")
check("G3 contradictions independent of the question established (another individual, binary facts, Dot's rule)",
      all(nx(cases[k]).mem.pindex.state == "contradiction_established"
          for k in ("another individual", "binary facts", "out-of-fragment rule (Dot)")))
check("G3 typical_ constant: labelled exhaustive fallback", nx(cases["typical_ constant"]).mem.pindex.final["reason"]
      == "typical_constant")
check("G3 Dot's counterexample: labelled exhaustive fallback, exhaustive witness",
      nx(DOT).mem.pindex.final["route"] == "exhaustive_fallback" and nx(DOT).mem.pindex.witness_kind == "exhaustive")

# ================================================================== G7: C1-C6 and the targeted control (r_touche > 0)
# targeted: a retract of a witness premise that changes the expected verdict
lg = gram(["Ada is a pilot.", "Every pilot is a flyer.", "Ada is not a flyer."])
d0 = lg.ask("Is Ada a flyer?", detail=True)
w0 = list(idx(lg).witness)
lg.retract("Ada is not a flyer.")
lg.lab.premise_index()
d1 = lg.ask("Is Ada a flyer?", detail=True)
r1 = memory_bench.check_answer(lg, d1)
check("r_touche>0 grammar: contradictory, then after the retract of the witness premise: yes",
      d0["answer"] == "contradictory" and bool(w0) and d1["answer"] == "yes", f"{d0['answer']} -> {d1['answer']}")
check("r_touche>0 grammar: no old witness, no old certificate, citations exact",
      not idx(lg).witness and idx(lg).state == "consistent_verified" and r1["pass"]
      and all("not a flyer" not in u["sentence"] for u in d1["support"]), str(r1))
L = ["pilot(ada).", "pilot(X) => flyer(X).", "not flyer(ada)."]
lm = nx(L)
a0, _s, _d = nx_ask(lm, "flyer(ada)")
nx_retract(lm, "not flyer(ada).")
a1, s1, d1 = nx_ask(lm, "flyer(ada)")
r1 = memory_bench.check_answer(lm, d1)
check("r_touche>0 NX: contradictory -> yes, no old witness or certificate, citations exact",
      a0 == "contradictory" and a1 == "yes" and not idx(lm).witness and idx(lm).state == "consistent_verified"
      and r1["pass"] and "not flyer(ada)." not in d1["support_lines"], f"{a0} -> {a1} {r1}")

# C1: two independent contradictions, retract the premise of the first: the second still detected
L = ["pilot(ada).", "flyer(X) => not swimmer(X).", "flyer(ada).", "swimmer(ada).", "flyer(bob).", "swimmer(bob)."]
lm = nx(L)
nx_retract(lm, "swimmer(ada).")
a, st, d = nx_ask(lm, "pilot(ada)")
check("C1 the second contradiction (bob) still detected after the first's retract", a == "contradictory"
      and idx(lm).state == "contradiction_established" and memory_bench.check_answer(lm, d)["pass"], a)
# C2: retract of the last support -> consistent_verified after the check
nx_retract(lm, "swimmer(bob).")
a, st, d = nx_ask(lm, "pilot(ada)")
check("C2 last support retracted: consistent_verified after the final check, selection answers",
      a == "yes" and idx(lm).state == "consistent_verified" and st["route"] == "selection", f"{a} {st.get('route')}")
# C3: identical NX premises from two sources, retracts one by one
lm = nx(["pilot(ada).", "pilot(X) => flyer(X).", "pilot(ada)."])
nx_retract(lm, "pilot(ada).", 0)
a, st, d = nx_ask(lm, "flyer(ada)")
ok_mid = a == "yes" and memory_bench.check_answer(lm, d)["pass"]
nx_retract(lm, "pilot(ada).", 0)
a2, _st, _d = nx_ask(lm, "flyer(ada)")
check("C3 duplicate line active until its last retract, citations on the remaining occurrence only",
      ok_mid and a2 == "unknown", f"{a} -> {a2}")
# C4: a retract that changes a name merge (repair 2: bare first names)
seq = ["lives_in(tariq_ali, rome).", "lives_in(tariq_aziz, paris).", "pilot(tariq_aziz).", "pilot(X) => flyer(X).",
       "not flyer(tariq)."]
res = {}
for mode in ("grouped", "per_write"):
    lm = nx(seq, mode=mode, repair=2)
    before = idx(lm).state
    nx_retract(lm, "lives_in(tariq_ali, rome).")
    res[mode] = (before, idx(lm).state, full_nx(lines_of(lm)))
check("C4 retract changing a name merge: grouped state = per_write rebuild = engine", res["grouped"][:2] == res["per_write"][:2]
      and (res["grouped"][1] == "contradiction_established") == (res["grouped"][2] == "contradictory"), str(res))
# C5: contradiction far from the question, unrelated retract, reload
lm = nx(DOT + ["swimmer(eve)."])
a0, _s, d0 = nx_ask(lm, "pilot(ada)")
nx_retract(lm, "swimmer(eve).")
a1, _s, d1 = nx_ask(lm, "pilot(ada)")
p = pathlib.Path(tempfile.mkdtemp()) / "m.json"
lm.save(p)
lm2 = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
lm2.premise_selection, lm2.premise_rebuild = True, "grouped"
lm2.load(p)
lm2.mem.premise_index()
a2, _s, d2 = nx_ask(lm2, "pilot(ada)")
check("C5 far contradiction detected before / after an unrelated retract and after reload, citations exact",
      a0 == a1 == a2 == "contradictory" and all(memory_bench.check_answer(x, d)["pass"]
                                                for x, d in ((lm, d1), (lm2, d2))), f"{a0} {a1} {a2}")
# C6 (= S0d on the grouped path): overflow, then a retract making the state checkable
with cap(1):
    lm = nx(NXQ + ["swimmer(bob)."])
s0 = idx(lm).state
nx_retract(lm, "swimmer(bob).")
a, st, _d = nx_ask(lm, "pilot(ann)")
check("C6 overflow then retract: undetermined -> consistent_verified after a completed final check",
      s0 == "undetermined" and idx(lm).state == "consistent_verified" and a == "yes" and st["route"] == "selection",
      f"{s0} -> {idx(lm).state}")

# ================================================================== G4 / V1: differential equivalence
PREDS = [f"p{k}" for k in range(14)]
INDS = [f"i{k}" for k in range(40)]


def rand_line(rng, h, n_ind=40, neg=0.12):
    r = rng.random()
    inds = INDS[:n_ind]
    if h and r < 0.06:
        return f"rel{rng.randint(1, 2)}({rng.choice(inds)}, {rng.choice(inds)})."
    if h and r < 0.09:
        return f"rel{rng.randint(1, 2)}(V, W) => {'not ' if rng.random() < min(.5, neg * 5) else ''}{rng.choice(PREDS)}(V)."
    if r < 0.55:
        return f"{'not ' if rng.random() < neg else ''}{rng.choice(PREDS)}({rng.choice(inds)})."
    a, b = rng.sample(PREDS, 2)
    if r < 0.8:
        return f"{a}(X) => {'not ' if rng.random() < neg * 2 else ''}{b}(X)."
    c = rng.choice([p for p in PREDS if p not in (a, b)])
    return f"{a}(X) & {b}(X) => {'not ' if rng.random() < neg * 2 else ''}{c}(X)."


def consistent_key(lm):
    s = idx(lm).state
    return "contradictory" if s == "contradiction_established" else s


def v1(seed, n_seq, steps):
    rng = random.Random(seed)
    bad, n_states, n_q, n_contra, n_fallback = [], 0, 0, 0, 0
    for s in range(n_seq):
        h = s % 2 == 1
        size = rng.randint(20, 200 if not QUICK else 60)
        n_ind, neg = max(4, size // 5), rng.choice((0.0, 0.005, 0.02, 0.08))   # both kinds of state
        lines = [rand_line(rng, h, n_ind, neg) for _ in range(size)]
        for step in range(steps):
            if step:
                if rng.random() < 0.5 and lines:
                    lines.pop(rng.randrange(len(lines)))
                else:
                    lines.append(rand_line(rng, h, n_ind, neg))
            g, w = nx(lines), nx(lines, mode="per_write")
            full = full_nx(lines)
            sg, sw = consistent_key(g), consistent_key(w)
            n_states += 1
            n_contra += full == "contradictory"
            n_fallback += idx(g).final["route"] != "closure"
            if not (sg == sw and (sg == "contradictory") == (full == "contradictory")):
                bad.append(("state", seed, s, step, sg, sw, full))
            for _ in range(3):
                q = f"{rng.choice(PREDS)}({rng.choice(INDS)})"
                ag, _st, dg = nx_ask(g, q)
                aw, _st2, _dw = nx_ask(w, q)
                n_q += 1
                ok = ag == aw == full_nx(lines, q)
                if ag != "unknown" and not memory_bench.check_answer(g, dg)["pass"]:
                    ok = False
                if not ok:
                    bad.append(("verdict", seed, s, step, q, ag, aw))
    return bad, n_states, n_q, n_contra, n_fallback


def v1_grammar(seed, n_seq, steps):
    rng = random.Random(seed + 1000)
    names = ["Ann", "Ben", "Cal", "Dan"]
    cats = ["pilot", "baker", "flyer", "swimmer", "singer"]
    bad, n = [], 0
    for _s in range(n_seq):
        texts = []
        for _ in range(rng.randint(20, 40)):
            r = rng.random()
            a, b = rng.sample(cats, 2)
            texts.append(f"{rng.choice(names)} is {'not ' if rng.random() < .3 else ''}a {a}." if r < .6 else
                         f"{'Every' if rng.random() < .6 else 'No'} {a} is a {b}.")
        for step in range(steps):
            if step and texts:
                texts.pop(rng.randrange(len(texts)))
            g, w = gram(texts), gram(texts, mode="per_write")
            full = ML.verdict(list(g.lab.items), "is(zz_fresh_individual,zz_probe)")
            n += 1
            if not (consistent_key(g) == consistent_key(w) and (consistent_key(g) == "contradictory") == (full == "contradictory")):
                bad.append(("state", seed, step, consistent_key(g), consistent_key(w), full))
            q = f"Is {rng.choice(names)} a {rng.choice(cats)}?"
            dg, dw = g.ask(q, detail=True), w.ask(q, detail=True)
            if dg["answer"] != dw["answer"] or ("selection" in dg and not memory_bench.check_answer(g, dg)["pass"]):
                bad.append(("verdict", seed, step, q, dg["answer"], dw["answer"]))
    return bad, n


for seed in (5, 11):
    bad, n_states, n_q, n_contra, n_fb = v1(seed, 6 if QUICK else 20, 4 if QUICK else 6)
    check(f"G4/V1 NX seed {seed}: grouped = per_write = engine on every state and closed question",
          not bad, f"{n_states} states ({n_contra} contradictory, {n_fb} exhaustive fallbacks), {n_q} questions, "
                   f"{len(bad)} divergences {bad[:3]}")
    bad, n = v1_grammar(seed, 3 if QUICK else 8, 3)
    check(f"G4/V1 grammar seed {seed}: grouped = per_write = engine", not bad, f"{n} states, {len(bad)} divergences {bad[:3]}")

print(("PASS" if all(RESULTS) else "FAIL") + f": {sum(RESULTS)}/{len(RESULTS)} step-3 grouped-rebuild tests")
