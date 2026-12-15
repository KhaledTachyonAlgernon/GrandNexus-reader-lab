#!/usr/bin/env python
"""
Logbook 251 (step 2 of the write-path repair, protocol v3: project files reports/profilage_protocole_v3_fr.md):
exclusive-time profile of the premise selection's write path (option ON) on the frozen n°242 sequences (aggregate sha
261cc9d04facc99e). Offline, 0 API call, development seeds 5 and 11 only (67 and 89 reserved), nothing in grandnexus/
is changed: timing wrappers are installed by this tool in its own process only.

Every instant of a cell is given to ONE (context, component) pair; the components of a context add up to its time
(the driver's own overhead is the component 'unattributed', which must stay <= 1% of the total, else the profile is
declared invalid). Contexts: build (the N writes and the first index construction), write (ordinary live writes),
rebuild_retract (journal replay without the retracted line + index reconstruction), rebuild_reload (save excluded:
load + index reconstruction), query, save. Components: store (telling / storing statements), journal_replay,
index_structures, closure_traversal, consistency_bookkeeping (incl. the trivial-satisfiability filter),
check_closure, check_exhaustive, selection, answer, parse (reading a statement or a question), save_file, journal_select (the bench's choice of the journal
entries to replay for an NX retract), unattributed.

Apart from the timed total (never added to it): c_final, one global engine check on the final state of every
reconstruction; c_struct, the removal of the retracted key from copies of the index lists; the predicate component
of every ordinary write that triggered an exhaustive check (union-find over predicates, all arities; no engine call).

  python -W ignore tools/memory_profile.py --check            # bench check on a NON-trial size (150), both conditions
  python -W ignore tools/memory_profile.py --run --expect-sha 261cc9d04facc99e   # the 8 cells, then the report
  python -W ignore tools/memory_profile.py --report           # recompute estimates and decisions from the cell files
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import memory_scale as MS                                     # noqa: E402  (frozen generator of n°242)

OUT = ROOT / "tests_lab" / "resultats" / "living" / "memory_profile"
CELLS = [(c, n, s) for c in ("F", "H1") for n in (300, 1000) for s in (5, 11)]
CAP = 900.0
COMPONENT_LIMIT = 0.5          # n°249/v2: a component above 50% of the active premises -> exhaustive (no gain)
B_SHARE = 0.25                 # v3: orientation threshold for track B
UNATTRIBUTED_MAX = 0.01        # v3: a profile whose unattributed time exceeds 1% of the total is invalid


class Prof:
    """Exclusive time per (context, component), with a stack of components."""

    def __init__(self):
        self.ctx = None
        self.stack = []                      # [component, start, child time]
        self.t = {}
        self.n = {}

    def enter(self, comp):
        self.stack.append([comp, time.perf_counter(), 0.0])

    def leave(self):
        comp, start, child = self.stack.pop()
        el = time.perf_counter() - start
        if self.ctx is not None:
            k = (self.ctx, comp)
            self.t[k] = self.t.get(k, 0.0) + el - child
            self.n[k] = self.n.get(k, 0) + 1
        if self.stack:
            self.stack[-1][2] += el

    def wrap(self, cls, name, comp):
        f = getattr(cls, name)
        prof = self

        def g(*a, **k):
            c = comp(*a, **k) if callable(comp) else comp
            prof.enter(c)
            try:
                return f(*a, **k)
            finally:
                prof.leave()
        g.__wrapped__ = f
        setattr(cls, name, g)


def run_cell(cond: str, n: int, seed: int, snap_path: str | None = None) -> dict:
    import socket
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = \
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("network disabled"))
    from types import SimpleNamespace
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.memory.living import Memory, PremiseIndex
    from grandnexus.nexus_logic import parse
    assert seed not in MS.RESERVED
    P = Prof()
    created = []
    orig_init = PremiseIndex.__init__

    def init(self, *a, **k):
        orig_init(self, *a, **k)
        created.append(self)
    PremiseIndex.__init__ = init
    P.wrap(LivingMemory, "_store_program", "store")
    P.wrap(LivingMemory, "_replay", "journal_replay")
    P.wrap(Memory, "_index", "index_structures")
    for m in ("add_fact", "add_rule", "add_other"):
        P.wrap(PremiseIndex, m, "index_structures")
    P.wrap(PremiseIndex, "_consistency", "consistency_bookkeeping")
    P.wrap(PremiseIndex, "_closure", "closure_traversal")
    P.wrap(Memory, "_check_state", lambda self, keys, lit: "check_exhaustive" if lit[1] == "zz_probe" else "check_closure")
    P.wrap(PremiseIndex, "select", "selection")
    P.wrap(Memory, "decide_goal", "answer")
    P.wrap(LivingMemory, "save", "save_file")
    n_checks = {"closure": 0, "exhaustive": 0}
    cs = Memory._check_state

    def counted(self, keys, lit):
        n_checks["exhaustive" if lit[1] == "zz_probe" else "closure"] += 1
        return cs(self, keys, lit)
    Memory._check_state = counted

    seq = MS.generate(seed, n, cond)
    lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
    lm.premise_selection = True
    lm.new_session()
    told, dropped = list(lm.journal), set()
    ctx_time = {}
    extra = {"c_final": [], "c_struct": [], "r_touche": 0, "r_mono": 0, "rebuilds": {"retract": 0, "reload": 0},
             "ordinary_exhaustive": [], "fallbacks": {}, "undetermined_states": 0}

    def ctx(name, f):
        P.ctx = name
        P.enter("unattributed")
        t = time.perf_counter()
        try:
            return f()
        finally:
            P.leave()
            ctx_time[name] = ctx_time.get(name, 0.0) + time.perf_counter() - t
            P.ctx = None

    def parsed(text):                                   # reading the statement / question: component 'parse'
        P.enter("parse")
        try:
            return parse(text, require_anchor=False)
        finally:
            P.leave()

    def write(s):
        line = MS.nxline(s)
        lm._store_program(line, line, parsed(line))

    def c_final(mem):                                   # apart: one global check on the final state of a rebuild
        idx = mem.pindex
        t = time.perf_counter()
        r = idx._check(list(idx.order), (True, "zz_probe", (idx.FRESH,)))
        extra["c_final"].append((time.perf_counter() - t, len(idx.order), r))

    def preds_of(x):
        if hasattr(x, "atom"):
            return {x.atom.pred}
        return {l.atom.pred for l in list(x.body) + [x.head]}

    def component_share(mem, line):                     # apart: predicate component of the new premise (no engine)
        parent = {}

        def find(a):
            while parent.setdefault(a, a) != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        active = {}
        for l, x in mem.statements:
            active[l] = preds_of(x)
        for ps in active.values():
            ps = list(ps)
            for p in ps[1:]:
                parent[find(ps[0])] = find(p)
        x = next((x for l, x in mem.statements if l == line), None)
        if x is None:
            return None
        root = find(next(iter(preds_of(x))))
        comp = sum(1 for ps in active.values() if find(next(iter(ps))) == root)
        return comp, len(active)

    ops = seq["ops"]
    nb = seq["build"]

    def build():
        for o in ops[:nb]:
            write(o["s"])
            told.append(lm.journal[-1])
        lm.mem.premise_index()
    ctx("build", build)
    snap_t = time.perf_counter()
    for o in ops[nb:]:
        if o["op"] == "write":
            before = n_checks["exhaustive"]
            t_ex0 = P.t.get(("write", "check_exhaustive"), 0.0)
            ctx("write", lambda: write(o["s"]))
            told.append(lm.journal[-1])
            if n_checks["exhaustive"] > before:
                t_ex = P.t.get(("write", "check_exhaustive"), 0.0) - t_ex0
                cmp = component_share(lm.mem, MS.nxline(o["s"]) if MS.nxline(o["s"]).endswith(".") else MS.nxline(o["s"]) + ".")
                extra["ordinary_exhaustive"].append((t_ex, cmp))
        elif o["op"] == "retract":
            line = MS.nxline(o["s"])
            key = line if line.endswith(".") else line + "."
            idx = lm.mem.pindex
            if idx.state == "undetermined" or idx.witness_kind == "exhaustive" or key in idx.witness:
                extra["r_touche"] += 1
            else:
                extra["r_mono"] += 1
            if key in idx.lits:                          # apart: c_struct on copies of the touched lists
                kind, lits = idx.lits[key]
                order = list(idx.order)
                lists = [list(idx.facts[l]) for l in lits] if kind == "fact" else \
                    [list(idx.rules[l]) for l in dict.fromkeys(lits)] if kind == "rule" else []
                t = time.perf_counter()
                for L in lists:
                    L.remove(key)
                order.remove(key)
                extra["c_struct"].append(time.perf_counter() - t)

            def rb():
                P.enter("journal_select")                # the replayed journal without the line (NX retract)
                j = next(k for k, e in enumerate(told) if e[0] == "program" and e[2] == line and k not in dropped)
                dropped.add(j)
                kept = [e for k, e in enumerate(told) if k not in dropped]
                P.leave()
                lm._replay(kept)
                lm.mem.premise_index()
            ctx("rebuild_retract", rb)
            extra["rebuilds"]["retract"] += 1
            c_final(lm.mem)
        elif o["op"] == "q":
            def q():
                lm.mem.decide_goal(parsed(f"? {o['cat']}({o['person'].lower()})."), detail=True)
            ctx("query", q)
            r = (lm.mem.last_selection or {}).get("route")
            extra["fallbacks"][r] = extra["fallbacks"].get(r, 0) + 1
        elif o["op"] == "save_reload":
            path = pathlib.Path(tempfile.mkdtemp()) / "mem.json"
            ctx("save", lambda: lm.save(path))
            lm2 = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
            lm2.premise_selection = True

            def rl():
                lm2.load(path)
                lm2.mem.premise_index()
            ctx("rebuild_reload", rl)
            extra["rebuilds"]["reload"] += 1
            told, dropped = list(lm2.journal), set()
            lm = lm2
            c_final(lm.mem)
        if snap_path and time.perf_counter() - snap_t > 5:
            pathlib.Path(snap_path).write_text(json.dumps(_result(cond, n, seed, seq, P, ctx_time, extra, created,
                                                                  n_checks, partial=True)), encoding="utf-8")
            snap_t = time.perf_counter()
    return _result(cond, n, seed, seq, P, ctx_time, extra, created, n_checks, partial=False)


def _result(cond, n, seed, seq, P, ctx_time, extra, created, n_checks, partial):
    table = {}
    for (c, comp), v in P.t.items():
        table.setdefault(c, {})[comp] = round(v, 5)
    total = sum(ctx_time.values())
    unattr = sum(d.get("unattributed", 0.0) for d in table.values())
    engine_checks = sum(i.write["engine_checks"] for i in created)
    return {"cond": cond, "reader": "nx", "n": n, "seed": seed, "sha": seq["sha"], "partial": partial,
            "total": round(total, 5), "contexts": {k: round(v, 5) for k, v in ctx_time.items()}, "table": table,
            "unattributed_share": round(unattr / total, 5) if total else None,
            "checks_counted": n_checks, "engine_checks_registry": engine_checks,
            "checks_match": n_checks["closure"] + n_checks["exhaustive"] - len(extra["c_final"]) == engine_checks,
            "extra": extra}


# ------------------------------------------------------------------------------------------------ estimates (v3 §3-4)
def estimates(r: dict) -> dict:
    T, ex = r["table"], r["extra"]
    checks = lambda c: T.get(c, {}).get("check_closure", 0.0) + T.get(c, {}).get("check_exhaustive", 0.0)  # noqa: E731
    cf = [x[0] for x in ex["c_final"]]
    cfin = sum(cf) / len(cf) if cf else 0.0
    nret, nrel = ex["rebuilds"]["retract"], ex["rebuilds"]["reload"]
    e_g_ret = checks("rebuild_retract") - nret * cfin
    e_g_rel = checks("rebuild_reload") - nrel * cfin
    cst = sum(ex["c_struct"]) / len(ex["c_struct"]) if ex["c_struct"] else 0.0
    e_a_ret = r["contexts"].get("rebuild_retract", 0.0) - (ex["r_touche"] * cfin + ex["r_mono"] * cst)
    e_b = 0.0
    for t_ex, cmp in ex["ordinary_exhaustive"]:
        if cmp and cmp[1] and cmp[0] / cmp[1] <= COMPONENT_LIMIT:
            e_b += t_ex * (1 - cmp[0] / cmp[1])
    ord_ex = T.get("write", {}).get("check_exhaustive", 0.0)
    after_a = r["total"] - e_a_ret - e_g_rel
    sizes = [c[0] / c[1] for _t, c in ex["ordinary_exhaustive"] if c and c[1]]
    return {"c_final_mean": round(cfin, 6), "c_struct_mean": round(cst, 8),
            "E_group_retract": round(e_g_ret, 4), "E_group_reload": round(e_g_rel, 4),
            "E_A_retract": round(e_a_ret, 4), "delta_A": round(e_a_ret - e_g_ret, 4), "E_B": round(e_b, 4),
            "ordinary_exhaustive_s": round(ord_ex, 4), "predicted_total_after_A": round(after_a, 4),
            "B_share_after_A": round(ord_ex / after_a, 4) if after_a > 0 else None,
            "component_share": {"n": len(sizes), "min": round(min(sizes), 3) if sizes else None,
                                "median": round(sorted(sizes)[len(sizes) // 2], 3) if sizes else None,
                                "max": round(max(sizes), 3) if sizes else None,
                                "above_50pct": sum(1 for x in sizes if x > COMPONENT_LIMIT)},
            "r_touche": ex["r_touche"], "r_mono": ex["r_mono"]}


def decide_rules(rs: list) -> dict:
    complete = [r for r in rs if not r["partial"]]
    # rule 1: stop after the grouped rebuild only if delta_A <= 0 on ALL complete cells (partial cells never alone)
    d1 = "not decided (no complete cell)" if not complete else \
        ("stop after step 3 (A adds nothing over the grouped rebuild)" if all(r["est"]["delta_A"] <= 0 for r in complete)
         else "keep order: step 3 then step 4 (A)")
    # rule 2a: orientation to B iff share >= 25% in at least one H cell on EACH seed; partial cells need a complete
    # cell of the same condition going the same way
    def oriented(r):
        s = r["est"]["B_share_after_A"]
        return s is not None and s >= B_SHARE
    H = [r for r in rs if r["cond"] != "F"]
    per_seed = {}
    for s in (5, 11):
        hs = [r for r in H if r["seed"] == s]
        per_seed[s] = any(oriented(r) for r in hs if not r["partial"]) or \
            (any(oriented(r) for r in hs if r["partial"]) and any(oriented(r) for r in H if not r["partial"]))
    if not any(not r["partial"] for r in H):
        d2 = "not decided (no complete H cell)"
    else:
        d2 = "oriented towards B (to confirm on the measured cost after A)" if all(per_seed.values()) else \
            "not oriented towards B"
    return {"rule1": d1, "rule2a": d2, "per_seed_B": per_seed}


# ------------------------------------------------------------------------------------------------ driver
def one(cond, n, seed, out: pathlib.Path, timeout=CAP) -> dict:
    snap = out.with_suffix(".partial.json")
    cmd = [sys.executable, "-W", "ignore", str(pathlib.Path(__file__).resolve()), "--cell",
           json.dumps({"cond": cond, "n": n, "seed": seed, "snap": str(snap)})]
    t = time.perf_counter()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        r = json.loads(snap.read_text(encoding="utf-8")) if snap.exists() else {"cond": cond, "n": n, "seed": seed,
                                                                                 "partial": True, "empty": True}
        r["partial"], r["status"] = True, "budget_exceeded"
    r["wall"] = round(time.perf_counter() - t, 1)
    r.setdefault("status", "ok")
    if snap.exists():
        snap.unlink()
    out.write_text(json.dumps(r) + "\n", encoding="utf-8")
    return r


def report(rs: list) -> dict:
    for r in rs:
        if not r.get("empty"):
            r["est"] = estimates(r)
    rs = [r for r in rs if not r.get("empty")]
    return {"cells": {f"{r['cond']}-nx-{r['n']}-s{r['seed']}": {
        "status": r["status"], "partial": r["partial"], "total": r["total"], "contexts": r["contexts"],
        "table": r["table"], "unattributed_share": r["unattributed_share"],
        "valid": r["unattributed_share"] is not None and r["unattributed_share"] <= UNATTRIBUTED_MAX and r["checks_match"],
        "checks_match": r["checks_match"], "fallbacks": r["extra"]["fallbacks"], "est": r["est"]} for r in rs},
        "decisions": decide_rules(rs),
        "assumptions": ["H-a incremental retract outside the witness costs c_struct (no engine call), within P-mono",
                        "H-b a component check costs in proportion to the premises forwarded",
                        "H-c c_final on the final state of a rebuild stands for a global check on neighbouring states",
                        "H-d component over-approximation after retracts neglected: E_B is an upper bound"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cell")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--expect-sha")
    a = ap.parse_args(argv)
    if a.cell:
        s = json.loads(a.cell)
        print(json.dumps(run_cell(s["cond"], s["n"], s["seed"], s.get("snap"))))
        return 0
    if a.check:                                        # non-trial size: bench check only
        d = pathlib.Path(tempfile.mkdtemp())
        ok = True
        for cond in ("F", "H1"):
            r = one(cond, 150, 5, d / f"{cond}-150.json")
            e = estimates(r)
            print(json.dumps({"cell": f"{cond}-nx-150-s5", "total": r["total"], "unattributed_share": r["unattributed_share"],
                              "checks_match": r["checks_match"], "checks": r["checks_counted"],
                              "registry": r["engine_checks_registry"], "contexts": r["contexts"], "est": e}))
            ok &= r["unattributed_share"] <= UNATTRIBUTED_MAX and r["checks_match"]
        print("CHECK PASS" if ok else "CHECK FAIL")
        return 0 if ok else 1
    if a.run:
        agg, _ = MS.aggregate_sha()
        if agg != a.expect_sha:
            print(f"STOP: aggregate sequence sha {agg} != expected {a.expect_sha}")
            return 2
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "grandnexus", "tools/memory_profile.py"], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        print(json.dumps({"executed_commit": head, "uncommitted": dirty or "none", "aggregate_sha": agg}), flush=True)
        OUT.mkdir(parents=True, exist_ok=True)
        for cond, n, seed in CELLS:
            path = OUT / f"{cond}-nx-{n}-{seed}.json"
            if path.exists():
                continue
            r = one(cond, n, seed, path)
            print(f"{cond}-nx-{n}-{seed}  {r['status']}  wall {r['wall']}  total {r.get('total')}", flush=True)
    rs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("*-nx-*.json"))
          if not p.name.endswith(".partial.json")]
    rep = report(rs)
    (OUT.parent / "memory_profile_251.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for k, c in rep["cells"].items():
        print(k, c["status"], "valid" if c["valid"] else "INVALID", json.dumps(c["est"]))
    print(json.dumps(rep["decisions"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
