#!/usr/bin/env python
"""
Logbook 242-243: scale-up trial of the premise selection (LivingMemory.premise_selection), offline, 0 API call,
development seeds 5 and 11 only (67 and 89 reserved), Dot's frozen bench untouched. Prints ids, counts, times and
shas, never generated texts.

Memories of N active premises (100, 300, 1,000, 3,000) and a frozen sequence of operations per (seed, N, condition):
  build      N writes (chains of 'Every / No' rules of depth 2-12 from a person's role; dead branches; facts about
             other persons; H conditions: binary facts and out-of-fragment rules at fixed positions)
  live       500 operations in a frozen order: 350 closed questions (half built decidable, half unknown), 100 adds,
             50 retracts (grammar: retract; NX: journal replay without the line)
  end        save, then reload
Conditions: F (fragment only, both readers), H1 / H10 / HX (NX only; HX adds a far conflict at live op 250 and
retracts it at op 375, with 4 checks of the same question Q*).
Strategies on the identical sequence: ON (option on, index forced after the build, after each retract and after the
reload), OFF (option off, current route), FULL (option off store, each question decided by the engine on all active
premises). Verification of ON / OFF verdicts against the full engine is timed apart and never enters a strategy cost.

  python -W ignore tools/memory_scale.py --dry-run                 # sequence shas (frozen in the logbook)
  python -W ignore tools/memory_scale.py --run --expect-sha <agg>  # the trial (cells in fresh processes)
  python -W ignore tools/memory_scale.py --cell '<json>'            # one repetition of one cell (internal)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import resource
import subprocess
import sys
import tempfile
import time
import tracemalloc

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "tests_lab" / "resultats" / "living" / "memory_scale"
SEEDS = (5, 11)
SIZES = (100, 300, 1000, 3000)
CONDITIONS = {"F": ("grammar", "nx"), "H1": ("nx",), "H10": ("nx",), "HX": ("nx",)}
STRATEGIES = ("FULL", "ON", "OFF")      # FULL first: its verdicts are the reference of ON and OFF (no re-computation)
LIVE_OPS, N_QUERIES, N_ADDS, N_RETRACTS = 500, 350, 100, 50
DETAIL_EVERY = 10                      # detailed answer measured on every 10th question (apart from the totals)
FIVE_MIN, CAP = 300.0, 900.0           # logbook 242: five-minute rule, 15-minute cap per repetition
RESERVED = (67, 89)

SYL = "ba be bi bo bu da de di do du ka ke ki ko ku la le li lo lu ma me mi mo mu na ne ni no nu ra re ri ro ru " \
      "ta te ti to tu va ve vi vo vu za ze zi zo zu".split()


def H(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------ generator
class Names:
    def __init__(self, rng):
        self.rng, self.used = rng, set()

    def person(self) -> str:
        while True:
            n = "".join(self.rng.choice(SYL) for _ in range(3)) + "o"
            if n not in self.used:
                self.used.add(n)
                return n.capitalize()

    def cat(self) -> str:
        while True:
            n = "ca" + "".join(self.rng.choice("bcdfghjlmnprstvz") + self.rng.choice("aeiou") for _ in range(2)) + "k"
            if n not in self.used:
                self.used.add(n)
                return n


def st_fact(p, c, neg=False):
    return {"k": "fact", "p": p, "c": c, "neg": neg}


def st_rule(a, b, neg=False):
    return {"k": "rule", "a": a, "b": b, "neg": neg}


def english(s) -> str:
    art = lambda w: "an" if w[0] in "aeiou" else "a"       # noqa: E731
    if s["k"] == "fact":
        return f"{s['p']} is {'not ' if s['neg'] else ''}{art(s['c'])} {s['c']}."
    if s["k"] == "rule":
        return f"{'No' if s['neg'] else 'Every'} {s['a']} is {art(s['b'])} {s['b']}."
    raise ValueError(s["k"])


def nxline(s) -> str:
    if s["k"] == "fact":
        return f"{'not ' if s['neg'] else ''}{s['c']}({s['p'].lower()})."
    if s["k"] == "rule":
        return f"{s['a']}(V) => {'not ' if s['neg'] else ''}{s['b']}(V)."
    if s["k"] == "bin":
        return f"{s['r']}({s['p'].lower()}, {s['q'].lower()})."
    if s["k"] == "orule":
        return f"{s['r']}(V, W) => not {s['c']}(V)."
    raise ValueError(s["k"])


def generate(seed: int, n: int, cond: str) -> dict:
    """The frozen memory and operation sequence of one (seed, size, condition); deterministic."""
    rng = random.Random(f"scale-{seed}-{n}-{cond}")
    names = Names(rng)
    n_h = {"F": 0, "H1": 1, "H10": 10, "HX": 10}[cond]
    core, dead, other, pairs = [], [], [], []
    chains = []
    others = [names.person() for _ in range(max(3, n // 20))]
    target_core = n // 2 - 2 * n_h
    while len(core) < target_core:
        d = rng.choice((2, 4, 8, 12))
        cs = [names.cat() for _ in range(d + 1)]
        p = names.person()
        pol = rng.random() < 0.5
        sts = [st_fact(p, cs[0])] + [st_rule(cs[i], cs[i + 1]) for i in range(d - 1)] + [st_rule(cs[d - 1], cs[d], pol)]
        core += sts
        chains.append({"person": p, "cats": cs, "expected": "no" if pol else "yes", "statements": [english(s) for s in sts]})
    all_cats = [c for ch in chains for c in ch["cats"][:-1]]
    while len(core) + len(dead) + len(other) < n - 2 * n_h:
        if rng.random() < 0.5:
            dead.append(st_rule(rng.choice(all_cats), names.cat()))
        else:
            other.append(st_fact(rng.choice(others), names.cat()))
    build = core + dead + other
    rng.shuffle(build)
    # H: binary fact + out-of-fragment rule at fixed positions (first at 5% of the build, others evenly up to 50%)
    hrules = []
    if n_h:
        pos = [max(1, int(0.05 * n))] + [int(0.05 * n + k * (0.45 * n) / max(1, n_h - 1)) for k in range(1, n_h)]
        for k, at in enumerate(pos):
            a, b = rng.sample(others, 2)
            r, c = f"likz{k}k", f"calz{k}k"
            pair = [{"k": "bin", "r": r, "p": a, "q": b}, {"k": "orule", "r": r, "c": c}]
            hrules.append({"at": at, "pair": pair, "subject": a, "calm": c})
        for h in sorted(hrules, key=lambda h: -h["at"]):
            build[h["at"]:h["at"]] = h["pair"]
    # Q*: a decidable question whose support is protected from the live retracts
    qstar = chains[0]
    protected = set(qstar["statements"])
    live = (["q"] * N_QUERIES) + (["add"] * N_ADDS) + (["retract"] * N_RETRACTS)
    rng.shuffle(live)
    ops = [{"op": "write", "s": s} for s in build]
    active = [s for s in build]
    qi = 0
    for k, kind in enumerate(live):
        if cond == "HX" and k == 250:
            ops.append({"op": "q", "person": qstar["person"], "cat": qstar["cats"][-1], "kind": "qstar_before"})
            h = hrules[0]
            conflict = st_fact(h["subject"], h["calm"])
            ops.append({"op": "write", "s": conflict, "tag": "conflict"})
            active.append(conflict)
            ops.append({"op": "q", "person": qstar["person"], "cat": qstar["cats"][-1], "kind": "qstar_conflict"})
        if cond == "HX" and k == 375:
            ops.append({"op": "retract", "s": conflict, "tag": "conflict"})
            active.remove(conflict)
            ops.append({"op": "q", "person": qstar["person"], "cat": qstar["cats"][-1], "kind": "qstar_removed"})
        if kind == "q":
            ch = rng.choice(chains)
            if qi % 2 == 0:
                ops.append({"op": "q", "person": ch["person"], "cat": ch["cats"][-1], "kind": "built_decidable"})
            else:
                other_ch = rng.choice([c for c in chains if c is not ch] or chains)
                ops.append({"op": "q", "person": ch["person"], "cat": other_ch["cats"][-1], "kind": "built_unknown"})
            qi += 1
        elif kind == "add":
            s = st_rule(rng.choice(all_cats), names.cat()) if rng.random() < 0.5 else st_fact(rng.choice(others), names.cat())
            ops.append({"op": "write", "s": s})
            active.append(s)
        else:
            cands = [s for s in active if s["k"] in ("fact", "rule") and english(s) not in protected
                     and not (s["k"] == "fact" and s["p"] in {h["subject"] for h in hrules})]
            s = rng.choice(cands)
            active.remove(s)
            ops.append({"op": "retract", "s": s})
    ops.append({"op": "save_reload"})
    if cond == "HX":
        ops.append({"op": "q", "person": qstar["person"], "cat": qstar["cats"][-1], "kind": "qstar_reloaded"})
    seq = {"seed": seed, "n": n, "cond": cond, "build": len(build), "ops": ops, "qstar": qstar["person"]}
    seq["sha"] = H(json.dumps(seq["ops"], sort_keys=True))
    return seq


def cells():
    for cond, readers in CONDITIONS.items():
        for reader in readers:
            for n in SIZES:
                for seed in SEEDS:
                    yield cond, reader, n, seed


def aggregate_sha() -> tuple:
    shas = {f"{s}-{n}-{c}": generate(s, n, c)["sha"] for c in CONDITIONS for n in SIZES for s in SEEDS}
    return H(json.dumps(shas, sort_keys=True))[:16], shas


# ------------------------------------------------------------------------------------------------ one repetition
def run_cell(cond: str, reader: str, n: int, seed: int, strategy: str, memory_pass: bool = False,
             rows_path: str | None = None) -> dict:
    """One repetition of one cell in this (fresh) process. Returns times, counters, verdicts."""
    import socket
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = \
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("network disabled"))
    from types import SimpleNamespace
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.memory.living import verdict
    from grandnexus.nexus_logic import decide, parse
    assert seed not in RESERVED
    from grandnexus.memory.living import Memory, Structured
    cons = {"closure_checks": 0, "closure_s": 0.0, "exhaustive_checks": 0, "exhaustive_s": 0.0}

    def timed(f):                       # consistency checks, cumulated over every index (re)construction
        def g(self, keys, lit):
            t = time.perf_counter()
            r = f(self, keys, lit)
            kind = "exhaustive" if lit[1] == "zz_probe" else "closure"
            cons[f"{kind}_checks"] += 1
            cons[f"{kind}_s"] += time.perf_counter() - t
            return r
        return g
    Memory._inconsistent = timed(Memory._inconsistent)
    Structured._inconsistent = timed(Structured._inconsistent)
    seq = generate(seed, n, cond)
    stream = open(rows_path, "w", encoding="utf-8") if rows_path else None
    if memory_pass:
        tracemalloc.start()
    on = strategy == "ON"

    def new_lm():
        if reader == "grammar":
            lm = LivingMemory(reader="grammar")
        else:
            lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
        lm.premise_selection = on
        return lm

    def index(lm):
        if on:
            (lm.lab if reader == "grammar" else lm.mem).premise_index()

    def write(lm, s):
        if reader == "grammar":
            lm.tell(english(s))
        else:
            line = nxline(s)
            lm._store_program(line, line, parse(line, require_anchor=False))

    def full_verdict(lm, p, c):
        if reader == "grammar":
            return verdict(list(lm.lab.items), f"is({p.lower()},{c})")
        lines = [l for l, _x in lm.mem.statements]
        return decide(parse("\n".join(lines + [f"? {c}({p.lower()})."]), require_anchor=False), use_knowledge=False).answer

    def ask(lm, p, c):
        if strategy == "FULL":
            return full_verdict(lm, p, c), None
        if reader == "grammar":
            d = lm._ask_grammar(f"Is {p} {'an' if c[0] in 'aeiou' else 'a'} {c}?")
            return d["answer"], d.get("selection")
        ans, _n, _g, _l = lm.mem.decide_goal(parse(f"? {c}({p.lower()})."), detail=True)
        return ans, lm.mem.last_selection

    def detailed(lm, p, c):
        if strategy == "FULL":
            if reader == "grammar":
                from grandnexus.memory.living import verdict_support
                return verdict_support(list(lm.lab.items), f"is({p.lower()},{c})")
            return full_verdict(lm, p, c)
        if reader == "grammar":
            return lm.ask(f"Is {p} {'an' if c[0] in 'aeiou' else 'a'} {c}?", detail=True)
        ans, _n, g, lines = lm.mem.decide_goal(parse(f"? {c}({p.lower()})."), detail=True)
        return lm._support_of_lines(lines, g, ans)

    def retract(lm, s):
        """grammar: LivingMemory.retract; NX (no retract, logbook 149): the journal replayed without the line."""
        if reader == "grammar":
            assert lm.retract(english(s)) == 1
            return
        line = nxline(s)
        j = next(k for k, e in enumerate(told) if e[0] == "program" and e[2] == line and k not in dropped)
        dropped.add(j)
        lm._replay([e for k, e in enumerate(told) if k not in dropped])

    T = {k: 0.0 for k in ("build", "index_build", "write_live", "retract", "query", "save", "reload")}
    nw = {"write_live": 0, "retract": 0, "query": 0}
    qtimes, dtimes, rows, sel = [], [], [], []
    lm = new_lm()
    lm.new_session()
    told, dropped = list(lm.journal), set()          # NX: every told entry, and the ones retracted
    t0 = time.perf_counter()
    ops = seq["ops"]
    nbuild = seq["build"]
    for o in ops[:nbuild]:
        write(lm, o["s"])
        told.append(lm.journal[-1])
    T["build"] = time.perf_counter() - t0
    t = time.perf_counter()
    index(lm)
    T["index_build"] = time.perf_counter() - t
    rss_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    qn = 0
    for o in ops[nbuild:]:
        if o["op"] == "write":
            t = time.perf_counter()
            write(lm, o["s"])
            T["write_live"] += time.perf_counter() - t
            nw["write_live"] += 1
            told.append(lm.journal[-1])
        elif o["op"] == "retract":
            t = time.perf_counter()
            retract(lm, o["s"])
            index(lm)
            T["retract"] += time.perf_counter() - t
            nw["retract"] += 1
        elif o["op"] == "q":
            t = time.perf_counter()
            ans, st = ask(lm, o["person"], o["cat"])
            dt = time.perf_counter() - t
            T["query"] += dt
            qtimes.append(dt)
            nw["query"] += 1
            row = {"i": qn, "kind": o["kind"], "answer": ans, "route": (st or {}).get("route")}
            rows.append(row)
            if stream is not None:                               # kept if the repetition hits the cap
                stream.write(json.dumps(row) + "\n")
                stream.flush()
            if st:
                sel.append(st)
            qn += 1
            if qn % DETAIL_EVERY == 0:
                t = time.perf_counter()
                detailed(lm, o["person"], o["cat"])
                dtimes.append(time.perf_counter() - t)
        elif o["op"] == "save_reload":
            path = pathlib.Path(tempfile.mkdtemp()) / "mem.json"
            t = time.perf_counter()
            lm.save(path)
            T["save"] = time.perf_counter() - t
            t = time.perf_counter()
            lm2 = new_lm()
            lm2.load(path)
            index(lm2)
            T["reload"] = time.perf_counter() - t
            told, dropped = list(lm2.journal), set()
            lm = lm2
        rss_peak = max(rss_peak, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    pidx = (lm.lab.pindex if reader == "grammar" else lm.mem.pindex) if on else None
    out = {"cond": cond, "reader": reader, "n": n, "seed": seed, "strategy": strategy, "sha": seq["sha"],
           "times": {k: round(v, 5) for k, v in T.items()}, "counts": nw,
           "total": round(sum(T.values()), 5),
           "query_p50": _pct(qtimes, .5), "query_p95": _pct(qtimes, .95), "query_max": max(qtimes),
           "detail_p50": _pct(dtimes, .5), "detail_p95": _pct(dtimes, .95),
           "rss_peak_kb": rss_peak, "rows": rows,
           "selection": {f: {"p50": _pct([s[f] for s in sel], .5), "p95": _pct([s[f] for s in sel], .95),
                             "max": max([s[f] for s in sel] or [0])}
                         for f in ("forwarded", "examined", "visits")} if sel else None,
           "routes": _count([s["route"] for s in sel]),
           "write_side_last_index": dict(pidx.write) if pidx else None,
           "consistency": {k: round(v, 5) if isinstance(v, float) else v for k, v in cons.items()}}
    if memory_pass:
        out["tracemalloc_peak_kb"] = tracemalloc.get_traced_memory()[1] // 1024
    return out


def _pct(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))], 6) if xs else None


def _count(xs):
    out = {}
    for x in xs:
        out[x] = out.get(x, 0) + 1
    return out


# ------------------------------------------------------------------------------------------------ driver
def one(spec: dict, timeout: float) -> dict:
    cmd = [sys.executable, "-W", "ignore", str(pathlib.Path(__file__).resolve()), "--cell", json.dumps(spec)]
    t = time.perf_counter()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    except subprocess.TimeoutExpired:
        return {"status": "budget_exceeded", "wall": round(time.perf_counter() - t, 1)}
    if p.returncode != 0:
        return {"status": "error", "stderr": p.stderr[-2000:], "wall": round(time.perf_counter() - t, 1)}
    r = json.loads(p.stdout.strip().splitlines()[-1])
    r["status"] = "ok"
    r["wall"] = round(time.perf_counter() - t, 1)
    return r


def run_all(expect: str) -> int:
    agg, shas = aggregate_sha()
    if agg != expect:
        print(f"STOP: aggregate sequence sha {agg} != expected {expect}")
        return 2
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "grandnexus", "tools/memory_scale.py"], cwd=ROOT,
                           capture_output=True, text=True).stdout.strip()
    print(json.dumps({"executed_commit": head, "uncommitted": dirty or "none", "aggregate_sha": agg}))
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    order = [(c, r, n, s) for n in SIZES for (c, r, _n, s) in cells() if _n == n]
    for cond, reader, n, seed in order:
        for strat in STRATEGIES:
            key = f"{cond}-{reader}-{n}-{seed}-{strat}"
            path = OUT / f"{key}.json"
            if path.exists():
                results.append(json.loads(path.read_text(encoding="utf-8")))
                continue
            spec = {"cond": cond, "reader": reader, "n": n, "seed": seed, "strategy": strat}
            skip = [x for x in results if x["cond"] == cond and x["reader"] == reader and x["seed"] == seed
                    and x["strategy"] == strat and x["n"] < n and x["status"] == "budget_exceeded"]
            if skip:
                rec = {**spec, "status": "not_executed", "reps": []}
            else:
                rows_path = OUT / f"{key}.rows.jsonl"
                reps = [one({**spec, "rows_path": str(rows_path)}, CAP)]
                if reps[0]["status"] != "ok":                    # verdicts given before the cap stay available
                    reps[0]["rows"] = [json.loads(l) for l in rows_path.read_text(encoding="utf-8").splitlines() if l]
                if reps[0]["status"] == "ok" and reps[0]["wall"] <= FIVE_MIN:
                    reps += [one(spec, CAP), one(spec, CAP)]
                    for r in reps[1:]:
                        r.pop("rows", None)                       # verdicts come from repetition 1
                status = "budget_exceeded" if any(r["status"] == "budget_exceeded" for r in reps) else \
                    ("error" if any(r["status"] == "error" for r in reps) else "ok")
                rec = {**spec, "status": status, "reps": reps, "n_reps": len(reps),
                       "rep_note": "3/3" if len(reps) == 3 else "1/3 repetition, variability not measured"}
                if status == "ok" and not memory_skip(reps):
                    mp = one({**spec, "memory_pass": True}, CAP)
                    rec["tracemalloc_peak_kb"] = mp.get("tracemalloc_peak_kb")
                else:
                    rec["tracemalloc_peak_kb"] = None
            path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            results.append(rec)
            r0 = rec.get("reps", [{}])[0] if rec.get("reps") else {}
            print(f"{key:28s} {rec['status']:16s} reps {len(rec.get('reps', []))} wall {r0.get('wall')} total {r0.get('total')}",
                  flush=True)
    return 0


def memory_skip(reps) -> bool:
    return len(reps) < 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--expect-sha")
    ap.add_argument("--cell")
    a = ap.parse_args(argv)
    if a.cell:
        spec = json.loads(a.cell)
        print(json.dumps(run_cell(spec["cond"], spec["reader"], spec["n"], spec["seed"], spec["strategy"],
                                  spec.get("memory_pass", False), spec.get("rows_path"))))
        return 0
    if a.dry_run:
        agg, shas = aggregate_sha()
        for k, v in shas.items():
            g = generate(*[int(x) if x.isdigit() else x for x in k.split("-")][:2], k.split("-")[2])
            print(f"  {k:12s} build {g['build']:5d} ops {len(g['ops']):5d} sha {v[:16]}")
        print(f"aggregate sequence sha {agg}")
        return 0
    if a.run:
        return run_all(a.expect_sha or "")
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
