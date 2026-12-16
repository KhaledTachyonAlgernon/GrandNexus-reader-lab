"""
Logbook 259: controls L1-L3 of the second targeted fix (premise selection, experimental, off by default).
Offline, 0 API call (the NX reader is driven through tell() with a scripted translator). Each test prints PASS or FAIL;
the last line says whether all passed.

  python -W ignore tests_lab/test_safety_259.py

L1  an ordinary selection neither traverses nor materialises the store; every full route forwards every active premise
    (incl. one the index never saw), with the memory's own sources; store_traversed apart from forwarded.
L2  typical_ merges of the engine: grammar categories (end to end, both write orders, rebuild, reload) and NX constants
    that appear only in the question; per_write = grouped = FULL; a question's merge leaves the registry untouched.
L3  an interrupted add to an INSTALLED index: cancelled (full previous state) or kept (= FULL, persistent) or explicitly
    undetermined; sources, provenance and journal concordant; same state after save + reload; a failed restore flags
    the memory incomplete.
Positive controls must FAIL at d301849 (logbook 259, L5).
"""
from __future__ import annotations

import copy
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

from grandnexus.cognition import living as CL                 # noqa: E402
from grandnexus.memory import living as ML                    # noqa: E402
from grandnexus.memory.living import verdict                  # noqa: E402

RESULTS.clear()
MODES = ("per_write", "grouped")


# ================================================================== spies
class SpyList(list):
    """A store list whose iteration is counted (a for loop, a generator, dict.fromkeys over it)."""
    n = 0

    def __iter__(self):
        SpyList.n += 1
        return super().__iter__()

    def __getitem__(self, k):
        if isinstance(k, slice):
            SpyList.n += 1
        return super().__getitem__(k)


class CountIter:
    """Wraps whatever the memory passes as `everything`: each enumeration is counted."""
    n = 0

    def __init__(self, obj):
        self.obj = obj

    def __iter__(self):
        CountIter.n += 1
        return iter(self.obj)


_orig_select = ML.PremiseIndex.select


def _spy_select(self, person, pred, budget=None, stored=None, everything=None, **kw):
    if everything is not None:
        if callable(everything):
            f = everything
            everything = (lambda: CountIter(f()))
        else:
            everything = CountIter(everything)
    return _orig_select(self, person, pred, budget, stored, everything, **kw)


ML.PremiseIndex.select = _spy_select


def reset_spies():
    SpyList.n = CountIter.n = 0


def install_spy(lm):
    if lm.reader == "grammar":
        lm.lab.items = SpyList(lm.lab.items)
    else:
        lm.mem.statements = SpyList(lm.mem.statements)


def translator():
    """Scripted NX reader (0 call): the told text is the program."""
    return SimpleNamespace(require_anchor=False,
                           translate=lambda text, q, lex: {"program": text, "parsed": parse(text, require_anchor=False)})


def nx_t(lines, mode, build=True):
    lm = LivingMemory(reader="translator", translator=translator(), repair=1)
    lm.premise_selection, lm.premise_rebuild = True, mode
    lm.new_session()
    for t in lines:
        lm.tell(t)
    if build:
        lm.mem.premise_index()
    return lm


def reload(lm, mode):
    p = pathlib.Path(tempfile.mkdtemp()) / "m.json"
    lm.save(p)
    if lm.reader == "grammar":
        lm2 = LivingMemory(reader="grammar")
    else:
        lm2 = LivingMemory(reader="translator", translator=translator(), repair=1)
    lm2.premise_selection, lm2.premise_rebuild = True, mode
    lm2.load(p)
    return lm2


def g_full(lg, goal):
    return verdict(list(lg.lab.items), goal)


FILL_G = [f"P{k} is a member." for k in range(30)]
FILL_N = [f"member(p{k})." for k in range(30)]

# ================================================================== L1a: ordinary selection, no store traversal
for mode in MODES:
    lg = gram(G + FILL_G, mode=mode)
    install_spy(lg)
    reset_spies()
    keys, st = lg.lab.select_idx("ada", "flyer")
    sel_counts = (SpyList.n, CountIter.n)
    reset_spies()
    d = lg.ask("Is Ada a flyer?", detail=True)
    ask_counts = (SpyList.n, CountIter.n)
    check(f"L1a grammar {mode}: route 'selection', 0 store iteration and 0 enumeration of everything in the selection",
          st.get("route") == "selection" and sel_counts == (0, 0) and d["answer"] == "yes",
          f"route {st.get('route')} (store, everything) selection {sel_counts}; whole ask (reported) {ask_counts}")
for mode in MODES:
    lm = nx_t(NXC + FILL_N, mode)
    install_spy(lm)
    reset_spies()
    lines = lm.mem._select_lines("flyer(ada)")
    st = lm.mem.last_selection or {}
    sel_counts = (SpyList.n, CountIter.n)
    reset_spies()
    a, _st, _d = nx_ask(lm, "flyer(ada)")
    ask_counts = (SpyList.n, CountIter.n)
    check(f"L1a NX {mode}: route 'selection', 0 store iteration and 0 enumeration of everything in the selection",
          st.get("route") == "selection" and sel_counts == (0, 0) and a == "yes",
          f"route {st.get('route')} (store, everything) selection {sel_counts}; whole ask (reported) {ask_counts}")


# ================================================================== L1b / L1c: every full route forwards the whole store
def l1_nx(label, mode, lines, goal, route, prep=None, budget=None):
    lm = nx_t(lines, mode)
    lm.premise_budget = budget
    if prep:
        prep(lm)
    a, st, d = nx_ask(lm, goal)
    _a, _n, _g, sent = lm.mem.decide_goal(parse(f"? {goal}."), detail=True)
    store = set(lines_of(lm))
    full = full_nx(lines_of(lm), goal)
    ck = memory_bench.check_answer(lm, d) if a != "unknown" else {"pass": True}
    check(f"L1b NX {mode} {label}: route {route}, forwarded = every active premise, answer = FULL, check_answer",
          st.get("route") == route and set(sent) == store and a == full and ck["pass"],
          f"route {st.get('route')} forwarded {len(set(sent))}/{len(store)} answer {a} FULL {full} check {ck['pass']}")
    check(f"L1c NX {mode} {label}: store_traversed = forwarded = store size",
          st.get("store_traversed") == len(store) and st.get("forwarded") == len(store),
          f"store_traversed {st.get('store_traversed')} forwarded {st.get('forwarded')} store {len(store)}")


def detach_tell(lm, text):
    held = lm.mem.pindex if lm.reader != "grammar" else lm.lab.pindex
    if lm.reader == "grammar":
        lm.lab.pindex = None
    else:
        lm.mem.pindex = None
    lm.tell(text)
    if lm.reader == "grammar":
        lm.lab.pindex = held
    else:
        lm.mem.pindex = held


for mode in MODES:
    l1_nx("desync", mode, ["medic(paul).", "medic(X) => graduate(X).", "calm(bob)."], "graduate(paul)",
          "fallback_undetermined", prep=lambda lm: detach_tell(lm, "not calm(bob)."))
    l1_nx("constant merge", mode, ["pilot(ada).", "swimmer(typical_zoe)."], "pilot(ada)", "fallback_constant_merge")
    l1_nx("out of fragment", mode, ["pilot(ada).", "loves(bob, carol).", "loves(V, W) => happy(V)."], "happy(bob)",
          "fallback_fragment")
    l1_nx("budget", mode, NXC + ["pilot(eve)."], "swimmer(ada)", "budget_exhausted_full", budget=1)
    l1_nx("exhaustive witness", mode, DOT, "pilot(ada)", "contradiction_exhaustive")


def l1_g(label, mode, texts, q, goal, route, prep=None, budget=None):
    lg = gram(texts, mode=mode)
    lg.premise_budget = budget
    if prep:
        prep(lg)
    keys, _st = lg.lab.select_idx(goal.split("(")[1].split(",")[0], goal.split(",")[1].rstrip(")"), budget)
    d = lg.ask(q, detail=True)
    st = d.get("selection") or {}
    n = len(lg.lab.items)
    ck = memory_bench.check_answer(lg, d) if d["answer"] != "unknown" else {"pass": True}
    check(f"L1b grammar {mode} {label}: route {route}, forwarded = every item, answer = FULL, check_answer",
          st.get("route") == route and sorted(keys) == list(range(n)) and d["answer"] == g_full(lg, goal) and ck["pass"],
          f"route {st.get('route')} forwarded {len(keys)}/{n} answer {d['answer']} FULL {g_full(lg, goal)}")
    check(f"L1c grammar {mode} {label}: store_traversed = forwarded = store size",
          st.get("store_traversed") == n and st.get("forwarded") == n,
          f"store_traversed {st.get('store_traversed')} forwarded {st.get('forwarded')} store {n}")


for mode in MODES:
    l1_g("desync", mode, ["Paul is a medic.", "Every medic is a graduate.", "Bob is a swimmer."], "Is Paul a graduate?",
         "is(paul,graduate)", "fallback_undetermined", prep=lambda lg: detach_tell(lg, "Bob is not a swimmer."))
    l1_g("budget", mode, G + ["Eve is a pilot."], "Is Ada a swimmer?", "is(ada,swimmer)", "budget_exhausted_full",
         budget=1)
for mode in MODES:                                  # L1c on the ordinary route
    lm = nx_t(NXC + FILL_N, mode)
    a, st, _d = nx_ask(lm, "flyer(ada)")
    check(f"L1c NX {mode}: route 'selection' -> store_traversed = 0, forwarded = selected",
          st.get("route") == "selection" and st.get("store_traversed") == 0 and st.get("forwarded", 0) < len(lines_of(lm)),
          f"store_traversed {st.get('store_traversed')} forwarded {st.get('forwarded')}")

# ================================================================== L2: typical_ merges
CODEX = ["Mira is a typical dancer.", "Mira is not a dancer.", "Paul is a doctor.", "Eve is a cook."]
CODEX_B = ["Mira is not a dancer.", "Mira is a typical dancer.", "Paul is a doctor.", "Eve is a cook."]
QS = [("Is Paul a doctor?", "is(paul,doctor)"), ("Is Mira a dancer?", "is(mira,dancer)"),
      ("Is Mira a typical dancer?", "is(mira,typical_dancer)")]
CONS = ["Mira is a typical dancer.", "Paul is a doctor.", "Eve is a cook."]
RULE = ["Every typical dancer is graceful.", "Mira is a dancer.", "Paul is a doctor.", "Eve is a cook."]
QR = [("Is Mira graceful?", "is(mira,graceful)"), ("Is Paul a doctor?", "is(paul,doctor)")]


def g_moments(texts, mode, qs):
    """Answers at three moments: before any rebuild, after an unrelated retract (rebuild), after save + reload."""
    lg = gram(texts, mode=mode)
    out = []
    for moment in ("before rebuild", "after retract", "after reload"):
        if moment == "after retract":
            lg.retract("Eve is a cook.")
        if moment == "after reload":
            lg = reload(lg, mode)
        for q, goal in qs:
            d = lg.ask(q, detail=True)
            full = g_full(lg, goal)
            ck = memory_bench.check_answer(lg, d) if d["answer"] != "unknown" else {"pass": True}
            out.append((moment, q, d["answer"], full, ck["pass"], (d.get("selection") or {}).get("route")))
    return out


for label, texts, qs in (("Codex, typical_ first", CODEX, QS), ("Codex, negation first", CODEX_B, QS),
                         ("consistent", CONS, QS[:2]), ("rule on typical dancer", RULE, QR)):
    answers = {}
    for mode in MODES:
        res = g_moments(texts, mode, qs)
        answers[mode] = [(m, q, a) for m, q, a, _f, _c, _r in res]
        bad = [(m, q, a, f, r) for m, q, a, f, ck, r in res if a != f or not ck]
        check(f"L2b grammar {mode} {label}: every answer = FULL, check_answer passes (3 moments)",
              not bad, f"{len(res) - len(bad)}/{len(res)}; first mismatch {bad[:1]}")
    check(f"L2b grammar {label}: per_write = grouped on every answer", answers["per_write"] == answers["grouped"])

for mode in MODES:
    for mem_lines, goal in ((["swimmer(zoe).", "pilot(ada)."], "swimmer(typical_zoe)"),
                            (["not swimmer(zoe).", "pilot(ada)."], "swimmer(typical_zoe)")):
        lm = nx_t(mem_lines, mode)
        ix = idx(lm)
        before = (ix.state, sorted(ix.merge_risk), list(ix.undetermined), list(ix.witness))
        a, st, d = nx_ask(lm, goal)
        full = full_nx(lines_of(lm), goal)
        ck = memory_bench.check_answer(lm, d) if a != "unknown" else {"pass": False}
        after = (ix.state, sorted(ix.merge_risk), list(ix.undetermined), list(ix.witness))
        a2, st2, _d2 = nx_ask(lm, "pilot(ada)")
        check(f"L2c NX {mode} '{mem_lines[0]}' ? {goal}: = FULL ({full}) with a proof that passes check_answer",
              a == full and full in ("yes", "no") and ck["pass"], f"answer {a} route {st.get('route')} check {ck['pass']}")
        check(f"L2c NX {mode} '{mem_lines[0]}': the question's merge leaves the registry untouched, next route 'selection'",
              before == after and st2.get("route") == "selection" and a2 == "yes", f"{before} -> {after}, next {st2.get('route')}")

# ================================================================== L3: interrupted add to an installed index
BASE_G, ADD_G, Q_G = ["Ada is a pilot.", "Zoe is a swimmer."], "Zoe is not a swimmer.", ("Is Ada a pilot?", "is(ada,pilot)")
BASE_N, ADD_N, Q_N = ["pilot(ada).", "swimmer(zoe)."], "not swimmer(zoe).", "pilot(ada)"


class Boom(Exception):
    pass


class Once:
    """Patch attribute `name` of `owner` so that its next call raises Boom once, then behaves normally."""

    def __init__(self, owner, name):
        self.owner, self.name, self.orig, self.fired = owner, name, getattr(owner, name), False

    def __enter__(self):
        orig, me = self.orig, self

        def f(*a, **k):
            if not me.fired:
                me.fired = True
                raise Boom(me.name)
            return orig(*a, **k)
        setattr(self.owner, self.name, f)
        return self

    def __exit__(self, *exc):
        setattr(self.owner, self.name, self.orig)
        return False


class BoomAppend(list):
    fired = False

    def append(self, x):
        if not BoomAppend.fired:
            BoomAppend.fired = True
            raise Boom("before journal")
        super().append(x)


def snapshot(lm):
    store = list(lm.lab.items) if lm.reader == "grammar" else lines_of(lm)
    prov = list(lm.lab.src) if lm.reader == "grammar" else copy.deepcopy(dict(lm.mem.line_src))
    return {"store": store, "prov": prov, "sources": copy.deepcopy(lm.sources), "texts": list(lm.texts),
            "journal": copy.deepcopy(lm.journal)}


def answer(lm):
    if lm.reader == "grammar":
        d = lm.ask(Q_G[0], detail=True)
        return d["answer"], d.get("support"), g_full(lm, Q_G[1]), d
    a, _st, d = nx_ask(lm, Q_N)
    return a, d.get("support"), full_nx(lines_of(lm), Q_N), d


def concordant(lm):
    j = lm.journal
    ok_src = all(s["journal"] < len(j) and j[s["journal"]][0] in ("tell", "program") and j[s["journal"]][1] == s["text"]
                 for s in lm.sources)
    if lm.reader == "grammar":
        ok_prov = all(s is None or s[0] < len(lm.sources) for s in lm.lab.src)
        n, ix = len(lm.lab.items), lm.lab.pindex
    else:
        ok_prov = all(s[0] < len(lm.sources) for v in lm.mem.line_src.values() for s in v)
        n, ix = len(lm.mem.statements), lm.mem.pindex
    synced = ix is None or ix.synced == n or ix.state == "undetermined"
    return ok_src and ok_prov and synced, (ok_src, ok_prov, synced)


def points(reader):
    if reader == "grammar":
        return [("inside PremiseIndex.add_fact", lambda lm: Once(ML.PremiseIndex, "add_fact")),
                ("inside the consistency check", lambda lm: Once(idx(lm), "check")),     # the index's bound check
                ("after the index, inside Structured.add", lambda lm: Once(ML.Structured, "_node")),
                ("after the store, before the journal", None)]
    return [("inside PremiseIndex.add_fact", lambda lm: Once(ML.PremiseIndex, "add_fact")),
            ("inside the consistency check", lambda lm: Once(idx(lm), "check")),
            ("after the index, inside Memory._edge", lambda lm: Once(ML.Memory, "_edge")),
            ("after the store, before the journal", None)]


for reader in ("grammar", "translator"):
    for mode in MODES:
        for label, patch in points(reader):
            lm = gram(BASE_G, mode=mode) if reader == "grammar" else nx_t(BASE_N, mode)
            pre = snapshot(lm)
            pre_ans = answer(lm)
            raised = False
            try:
                if patch is None:
                    BoomAppend.fired = False
                    lm.texts = BoomAppend(lm.texts)
                    try:
                        lm.tell(ADD_G if reader == "grammar" else ADD_N)
                    finally:
                        lm.texts = list(lm.texts)
                else:
                    with patch(lm):
                        lm.tell(ADD_G if reader == "grammar" else ADD_N)
            except Boom:
                raised = True
            post = snapshot(lm)
            a, sup, full, d = answer(lm)
            incomplete = getattr(lm, "incomplete", None)
            ix = idx(lm)
            cancelled = post == pre and (a, sup) == pre_ans[:2]
            told = ADD_G if reader == "grammar" else ADD_N
            kept = any(e[1:2] == [told] for e in post["journal"]) and a == full \
                and (a == "unknown" or memory_bench.check_answer(lm, d)["pass"])
            undetermined = (incomplete or (ix is not None and ix.state == "undetermined")) and a not in ("yes", "no")
            tag = f"{reader} {mode} {label}"
            check(f"L3abc {tag}: cancelled (previous state) or kept (= FULL) or explicitly undetermined",
                  raised and (cancelled or kept or undetermined),
                  f"raised {raised} answer {a} FULL {full} cancelled {cancelled} kept {kept} undetermined {bool(undetermined)}")
            ok, parts = concordant(lm)
            check(f"L3d {tag}: sources / provenance / journal / index count concordant", ok, str(parts))
            usable = not incomplete
            if usable:
                lm2 = reload(lm, mode)
                a2, sup2, _f2, _d2 = answer(lm2)
                check(f"L3e {tag}: same verdict and citations after save + reload", (a2, sup2) == (a, sup),
                      f"{a}/{a2} citations equal {sup == sup2}")
                nxt = "Eve is a cook." if reader == "grammar" else "cook(eve)."
                lm.tell(nxt)
                sid = len(lm.sources) - 1
                pos = lm.sources[sid]["journal"]
                own = lm.reader == "grammar" and lm.lab.src[-1][0] == sid or \
                    lm.reader != "grammar" and any(s[0] == sid for s in lm.mem.line_src.get(ML._line_key(nxt), []))
                ok_next = (pos == len(lm.journal) - 1 and lm.journal[pos][1] == nxt and own
                           and len({s["journal"] for s in lm.sources}) == len(lm.sources))
                check(f"L3d {tag}: the next write gets its own journal position and citation", ok_next,
                      f"source {sid} -> journal {pos}/{len(lm.journal) - 1} own {own} "
                      f"positions unique {len({s['journal'] for s in lm.sources}) == len(lm.sources)}")

# L3f: a failing restore flags the memory incomplete
for reader in ("grammar", "translator"):
    for mode in MODES:
        lm = gram(BASE_G, mode=mode) if reader == "grammar" else nx_t(BASE_N, mode)
        orig_replay = CL.LivingMemory._replay

        def bad_replay(self, journal):
            orig_replay(self, journal[:1])
            raise Boom("replay")
        BoomAppend.fired = False
        lm.texts = BoomAppend(lm.texts)
        CL.LivingMemory._replay = bad_replay
        raised = False
        try:
            lm.tell(ADD_G if reader == "grammar" else ADD_N)
        except Boom:
            raised = True
        finally:
            CL.LivingMemory._replay = orig_replay
        flagged = bool(getattr(lm, "incomplete", None))
        d = lm.ask(Q_G[0] if reader == "grammar" else "Is Ada a pilot?", detail=True) if flagged else {}
        refuse = []
        for op in (lambda: lm.save(pathlib.Path(tempfile.mkdtemp()) / "m.json"), lambda: lm.tell("Eve is a cook.")):
            try:
                op()
                refuse.append(False)
            except RuntimeError:
                refuse.append(True)
        check(f"L3f {reader} {mode}: a failed restore flags the memory incomplete; ask unknown, save and tell refuse",
              raised and flagged and d.get("answer") == "unknown" and d.get("unknown_reason") == "incomplete_memory"
              and all(refuse), f"raised {raised} flagged {flagged} answer {d.get('answer')} refuse {refuse}")

ML.PremiseIndex.select = _orig_select
n_ok = sum(RESULTS)
print(f"{'ALL PASS' if all(RESULTS) else 'FAIL'}  {n_ok}/{len(RESULTS)} logbook 259 controls")
