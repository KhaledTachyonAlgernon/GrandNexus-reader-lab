#!/usr/bin/env python
"""
Context borne by the source or by the intermediate (logbook 207, sandbox). Offline, 0 API call, development seeds 5
and 11 only. Two binary attributes told as kinds (A pilot / baker, B swimmer / painter, crossed 6/6/6/6); per seed 12
situations: 4 source-borne, 4 intermediate-borne, 2 both, 2 neither; 10 dev + 10 held-out worlds each. Learners:
L1 bearer learner (path_mining.bearer_learn / bearer_decide, Dot's semantics), L1s the same restricted to the source,
L2 global rule, L4 abstain. Criteria J1-J9 in logbook 207.

  python -W ignore tools/path_bearer.py --cases            # the three hand-written development cases
  python -W ignore tools/path_bearer.py --seed 5 --trace    # counting of a positive mixed pair (dev world)
  python -W ignore tools/path_bearer.py --seed 5
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
import time
from math import comb

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from living_bench import DEBUG_SEEDS, NAMES                                                    # noqa: E402
import path_mining as B                                                                         # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

ATTRS = {"A": ("pilot", "baker"), "B": ("swimmer", "painter")}
KIND2ATTR = {v: a for a, vs in ATTRS.items() for v in vs}
TYPES = ["source"] * 4 + ["intermediate"] * 4 + ["both"] * 2 + ["neither"] * 2
N_DEV, N_HELD = 10, 10
RESERVED = (67, 83)
RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"


def sign(w: int, l: int) -> float:
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


def situations(seed: int) -> list:
    rng = random.Random(seed * 7919 + 207)
    out, seen = [], set()
    for typ in TYPES:
        while True:
            t, r1, r2, r3 = rng.sample(B.VERBS, 4)
            d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
            if (t, r1, d1, r2, d2) not in seen:
                seen.add((t, r1, d1, r2, d2))
                break
        attr = rng.choice(sorted(ATTRS))
        value = rng.choice(ATTRS[attr])
        out.append({"type": typ, "target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3, "attr": attr, "value": value})
    return out


def make_world(sit: dict, wseed: int) -> dict:
    rng = random.Random(wseed)
    people = [n.lower() for n in rng.sample(NAMES, B.N_PEOPLE)]
    order = people[:]
    rng.shuffle(order)
    attrs = {p: {"A": ATTRS["A"][i % 2], "B": ATTRS["B"][(i // 2) % 2]} for i, p in enumerate(order)}   # 6/6/6/6
    pairs = [(a, b) for a in people for b in people if a != b]
    links = {}
    for v in B.VERBS:
        if v in (sit["target"], sit["decoy"]):
            continue
        links[v] = set(rng.sample(pairs, B.N_LINKS))
    decoy = set(rng.sample(sorted(links[sit["r2"]]), B.N_LINKS // 2))
    while len(decoy) < B.N_LINKS:
        decoy.add(rng.choice(pairs))
    links[sit["decoy"]] = decoy
    idx = PM.LinkIndex([(v, a, b) for v, s in links.items() for a, b in s])
    via = PM.body_pairs_via(idx, (sit["r1"], sit["d1"], sit["r2"], sit["d2"]))
    ok = lambda p: attrs[p][sit["attr"]] == sit["value"]                                   # noqa: E731
    target = set()
    for x in sorted(people):
        kept = [(a, z) for a, z in sorted(via) if a == x and rng.random() < B.P_RULE]
        if sit["type"] == "both" or (sit["type"] == "source" and ok(x)):
            true = kept
        elif sit["type"] == "intermediate":
            true = [p for p in kept if any(ok(y) for y in via[p])]
        else:
            true = []
        target |= set(true)
        others = [z for z in sorted(people) if z != x and (x, z) not in target]
        target |= {(x, z) for z in rng.sample(others, len(kept) - len(true))}       # activity kept, pairing lost
    base = len(target)
    while len(target) < base + round(B.NOISE * base):
        target.add(rng.choice(pairs))
    links[sit["target"]] = target
    return {"people": people, "attrs": attrs, "facts": sorted((v, a, b) for v, s in links.items() for a, b in s),
            "target": target, "via": via}


def domain(sit: dict, w: dict, pair) -> bool:
    ok = lambda p: w["attrs"][p][sit["attr"]] == sit["value"]                              # noqa: E731
    if sit["type"] == "both":
        return True
    if sit["type"] == "source":
        return ok(pair[0])
    if sit["type"] == "intermediate":
        return pair in w["via"] and any(ok(y) for y in w["via"][pair])
    return False


def tell(world: dict, target: str, mask: bool):
    gn = B.boot_grammar()
    gn.new_session()
    for p in sorted(world["attrs"]):
        for a in sorted(world["attrs"][p]):
            gn.tell(f"{p.capitalize()} is a {world['attrs'][p][a]}.")
    for v, a, b in world["facts"]:
        if mask and v == target:
            continue
        gn.tell(B.sentence(v, a, b))
    return gn


def told_attrs(gn, people) -> dict:
    out = {}
    for it in gn.core_modules["living_memory"].lab.items:
        m = B.PM_ATOM.match(it[1]) if it[0] == "fact" else None
        if m and not m.group(1) and m.group(2) == "is" and m.group(3) in people and m.group(4) in KIND2ATTR:
            out.setdefault(m.group(3), {})[KIND2ATTR[m.group(4)]] = m.group(4)
    return out


def describe_rule(r) -> str:
    if r is None:
        return "nothing proposed"
    ctx = "no context" if r["role"] is None else f"bearer {r['role']}, attribute {r['attr']}: {r['admitted']} admitted, {r['excluded']} excluded"
    return f"{PM.describe(r['body'], r['target'])} [{ctx}]"


# ---------------------------------------------------------------- one situation
def run_situation(seed: int, si: int, sit: dict, offsets=(3500, 3700)) -> dict:
    tgt = sit["target"]
    dev = [make_world(sit, seed * 100000 + si * 1000 + w + offsets[0]) for w in range(N_DEV)]
    held = [make_world(sit, seed * 100000 + si * 1000 + w + offsets[1]) for w in range(N_HELD)]
    mem, attrs_list, mismatch = [], [], 0
    for w in dev:
        gn = tell(w, tgt, mask=False)
        facts = B.told_facts(gn, w["people"])
        at = told_attrs(gn, w["people"])
        gn.shutdown()
        mismatch += len(set(facts) ^ set(w["facts"])) + sum(at.get(p) != a for p, a in w["attrs"].items())
        mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
        attrs_list.append(at)
    r1 = PM.bearer_learn(mem, attrs_list, tgt)
    r1s = PM.bearer_learn(mem, attrs_list, tgt, roles=("x",))
    rows = PM.mine(mem, tgt, B.MIN_SUPPORT, B.T)
    glob = next((r["body"] for r in rows if r["proposed"]), None)
    per, j9_bad, j9_checked = [], 0, 0
    trace = {"cited": 0, "cited_ok": 0, "mixed_conjectured": 0, "mixed_cite_ok": 0, "mixed_evaluated": 0}
    example = None
    for wi, w in enumerate(held):
        gn = tell(w, tgt, mask=True)
        facts = B.told_facts(gn, w["people"])
        at = told_attrs(gn, w["people"])
        idx = PM.LinkIndex(facts)
        gold = set(w["target"])
        d1 = PM.bearer_decide(idx, at, r1)
        l1 = {p for p, d in d1.items() if d["conjecture"]}
        l1s = {p for p, d in PM.bearer_decide(idx, at, r1s).items() if d["conjecture"]}
        l2 = PM.body_pairs(idx, glob) if glob else set()
        probe = sorted(gold | l1 | l2)
        sample = random.Random(seed * 100000 + si * 1000 + wi + 3950).sample(sorted(facts), 30)
        before = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        after = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        n = len(probe)
        j9_checked += len(before)
        j9_bad += sum(x != "unknown" for x in before[:n] + after[:n]) + sum(x != "yes" for x in before[n:] + after[n:])
        gn.shutdown()
        if sit["type"] == "intermediate" and r1:                  # logbook 209: mixed pairs of the learnt body evaluated
            trace["mixed_evaluated"] += sum(1 for p, ys in PM.body_pairs_via(idx, r1["body"]).items()
                                            if len({at[y][sit["attr"]] for y in ys}) > 1)
        if sit["type"] == "intermediate" and r1:                  # every L1 conjecture (logbook 209: whatever the bearer)
            for p in l1:
                ys = d1[p]["cite"]
                good = bool(ys) and all(at[y][sit["attr"]] == sit["value"] for y in ys)
                trace["cited"] += 1
                trace["cited_ok"] += good
                vals = {at[y][sit["attr"]] for y in w["via"].get(p, ())}
                if len(vals) > 1:
                    trace["mixed_conjectured"] += 1
                    trace["mixed_cite_ok"] += good and len(ys) < len(w["via"][p])
                    if example is None and p in gold:
                        stopped = [(q, d) for q, d in sorted(d1.items()) if not d["conjecture"] and q in l2]
                        example = {"world": wi, "pair": p, "paths": {y: at[y][sit["attr"]] for y in sorted(w["via"][p])},
                                   "decision": d1[p], "abstained": [stopped[0][0], stopped[0][1]] if stopped else None}
        row = {"world": wi}
        pairs = [(a, b) for a in w["people"] for b in w["people"] if a != b]
        for name, pred in (("L1", l1), ("L1s", l1s), ("L2", l2), ("L4", set())):
            for dom in (True, False):
                P = [p for p in pairs if domain(sit, w, p) == dom]
                pr = {p for p in P if p in pred}
                g = {p for p in P if p in gold}
                row[f"{name}_{'in' if dom else 'out'}"] = {"right": len(pr & g), "wrong": len(pr - g),
                                                           "abstain": len(P) - len(pr), "missed": len(g - pr)}
        per.append(row)
    truth = {"source": ("x", sit["attr"]), "intermediate": ("y", sit["attr"])}.get(sit["type"])
    got = (r1["role"], r1.get("attr")) if r1 and r1["role"] else None
    got_s = (r1s["role"], r1s.get("attr")) if r1s and r1s["role"] else None
    return {"situation": si, "type": sit["type"], "sit": sit, "reader_mismatch_dev": mismatch,
            "L1_rule": describe_rule(r1), "L1s_rule": describe_rule(r1s), "global": PM.describe(glob, tgt) if glob else None,
            "bearer_truth": truth, "bearer_learnt": got,
            "bearer_right": (got == truth and r1.get("admitted") == sit["value"]) if truth else (got is None),
            "bearer_right_L1s": (got_s == truth and r1s.get("admitted") == sit["value"]) if truth else (got_s is None),
            "worlds": per, "trace": trace, "j9": {"checked": j9_checked, "bad": j9_bad}, "example": example}


def tot(sits, L, dom):
    t = {"right": 0, "wrong": 0, "abstain": 0, "missed": 0}
    for s in sits:
        for w in s["worlds"]:
            for f in t:
                t[f] += w[f"{L}_{dom}"][f]
    return t


def net(sits, L):
    return [w[f"{L}_in"]["right"] - w[f"{L}_in"]["wrong"] + w[f"{L}_out"]["right"] - w[f"{L}_out"]["wrong"] for s in sits for w in s["worlds"]]


def wl(a, b):
    return sum(x > y for x, y in zip(a, b)), sum(x < y for x, y in zip(a, b))


def verdict(res: list) -> dict:
    by = {t: [s for s in res if s["type"] == t] for t in ("source", "intermediate", "both", "neither")}
    out = {"by_type": {t: {f"{L}_{d}": tot(g, L, d) for L in ("L1", "L1s", "L2", "L4") for d in ("in", "out")} for t, g in by.items()}}
    ctx = by["source"] + by["intermediate"]
    ctrl = by["both"] + by["neither"]
    out["J1"] = {"right_bearer": sum(s["bearer_right"] for s in ctx), "of": len(ctx),
                 "controls_without_context": sum(s["bearer_right"] for s in ctrl), "of_controls": len(ctrl),
                 "learnt": [(s["type"], s["bearer_truth"], s["bearer_learnt"]) for s in res]}
    out["J1"]["pass"] = out["J1"]["right_bearer"] >= 7 and out["J1"]["controls_without_context"] >= 3
    for key, t in (("J2", "intermediate"), ("J3", "source")):
        b = out["by_type"][t]
        out[key] = {"L1_wrong_out": b["L1_out"]["wrong"], "L2_wrong_out": b["L2_out"]["wrong"],
                    "L1_right_in": b["L1_in"]["right"], "L2_right_in": b["L2_in"]["right"]}
        out[key]["pass"] = b["L1_out"]["wrong"] <= 0.25 * b["L2_out"]["wrong"] and b["L1_in"]["right"] >= 0.90 * b["L2_in"]["right"]
    wi, li = wl(net(by["intermediate"], "L1"), net(by["intermediate"], "L1s"))
    ws, ls = wl(net(by["source"], "L1"), net(by["source"], "L1s"))
    out["J4"] = {"intermediate_won": wi, "intermediate_lost": li, "p": sign(wi, li), "source_won": ws, "source_lost": ls}
    out["J4"]["pass"] = wi > li and sign(wi, li) < 0.05 and ls <= ws
    w5, l5 = wl(net(ctx, "L1"), net(ctx, "L2"))
    out["J5"] = {"won": w5, "lost": l5, "p": sign(w5, l5), "pass": w5 > l5 and sign(w5, l5) < 0.05}
    bb, bn = out["by_type"]["both"], out["by_type"]["neither"]
    silent = sum(1 for s in by["neither"] if all(w["L1_out"]["right"] + w["L1_out"]["wrong"] == 0 for w in s["worlds"]))
    out["J6"] = {"both_L1": [bb["L1_in"]["right"], bb["L1_in"]["wrong"]], "both_L2": [bb["L2_in"]["right"], bb["L2_in"]["wrong"]],
                 "neither_silent": silent, "of": len(by["neither"])}
    out["J6"]["pass"] = (bb["L1_in"]["right"] >= 0.90 * bb["L2_in"]["right"] and bb["L1_in"]["wrong"] <= 1.10 * bb["L2_in"]["wrong"]
                         and silent == len(by["neither"]))
    tr = {k: sum(s["trace"][k] for s in res) for k in ("cited", "cited_ok", "mixed_conjectured", "mixed_cite_ok")}
    out["J7"] = dict(tr, **{"pass": tr["cited"] > 0 and tr["cited_ok"] == tr["cited"] and tr["mixed_cite_ok"] == tr["mixed_conjectured"]})
    out["J9"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    out["J9"]["pass"] = out["J9"]["bad"] == 0
    return out


# ---------------------------------------------------------------- hand-written cases and counting trace
def cases() -> list:
    """J8: three development cases with a rule borne by the intermediate (B: swimmer admitted, painter excluded)."""
    rule = {"body": ("mentor", PM.FWD, "help", PM.FWD), "target": "advise", "role": "y", "attr": "B",
            "admitted": "swimmer", "excluded": "painter"}
    out = []
    # (a) one admissible and one excluded path
    idx = PM.LinkIndex([("mentor", "ann", "sam"), ("help", "sam", "zoe"), ("mentor", "ann", "pia"), ("help", "pia", "zoe")])
    d = PM.bearer_decide(idx, {"sam": {"B": "swimmer"}, "pia": {"B": "painter"}}, rule)[("ann", "zoe")]
    out.append(("a", d, d["conjecture"] and d["cite"] == ["sam"]))
    # (b) only excluded paths
    d = PM.bearer_decide(idx, {"sam": {"B": "painter"}, "pia": {"B": "painter"}}, rule)[("ann", "zoe")]
    out.append(("b", d, not d["conjecture"] and d["reason"].startswith("excluded") and "sam is painter" in d["reason"]))
    # (c) unknown context, no other support
    idx1 = PM.LinkIndex([("mentor", "ann", "sam"), ("help", "sam", "zoe")])
    d = PM.bearer_decide(idx1, {}, rule)[("ann", "zoe")]
    out.append(("c", d, not d["conjecture"] and d["reason"].startswith("information missing")))
    return out


def counting_trace(seed: int) -> dict:
    """A positive mixed pair from a development world of the first intermediate-borne situation, and how it counts."""
    sits = situations(seed)
    si = next(i for i, s in enumerate(sits) if s["type"] == "intermediate")
    sit = sits[si]
    dev = [make_world(sit, seed * 100000 + si * 1000 + w + 3500) for w in range(N_DEV)]
    mem = [(PM.LinkIndex(w["facts"]), PM.target_pairs(w["facts"], sit["target"])) for w in dev]
    at = [w["attrs"] for w in dev]
    body = (sit["r1"], sit["d1"], sit["r2"], sit["d2"])
    table = PM.bearer_table(mem, at, body, [("y", sit["attr"]), ("x", sit["attr"])])
    found = [(wi, p) for wi, w in enumerate(dev) for p in sorted(w["via"])
             if p in w["target"] and len({w["attrs"][y][sit["attr"]] for y in w["via"][p]}) > 1]
    if not found:
        return {"situation": si, "pair": None}
    wi, pair = found[0]
    w = dev[wi]
    return {"situation": si, "dev_world": wi, "rule": PM.describe(body, sit["target"]), "attr": sit["attr"], "working_value": sit["value"],
            "pair": pair, "intermediates": {y: w["attrs"][y][sit["attr"]] for y in sorted(w["via"][pair])},
            "y_table": table[("y", sit["attr"])], "x_table": table[("x", sit["attr"])]}


def run(seed: int) -> dict:
    t0 = time.time()
    res = []
    for si, sit in enumerate(situations(seed)):
        res.append(run_situation(seed, si, sit))
        print(f"  situation {si + 1}/{len(TYPES)} ({sit['type']}) {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    c = cases()
    out = {"seed": seed, "verdict": verdict(res), "cases": [(n, d, ok) for n, d, ok in c], "J8": all(ok for _n, _d, ok in c),
           "counting_trace": counting_trace(seed), "situations": res, "seconds": round(time.time() - t0, 1)}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_bearer_seed{seed}.json").write_text(json.dumps(out, indent=1, default=list), encoding="utf-8")
    return out


def selftest() -> None:
    assert all(ok for _n, _d, ok in cases())
    s = situations(5)
    assert [x["type"] for x in s] == TYPES
    w = make_world(s[4], 77)
    from collections import Counter
    assert Counter((a["A"], a["B"]) for a in w["attrs"].values()) == Counter({k: 6 for k in
           [(p, q) for p in ATTRS["A"] for q in ATTRS["B"]]}), "attributes must be crossed 6/6/6/6"
    gn = tell(w, s[4]["target"], mask=False)
    assert told_attrs(gn, w["people"]) == w["attrs"]
    gn.shutdown()
    print("ALL OK (selftest)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--cases", action="store_true")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.cases:
        for n, d, ok in cases():
            print(f"case {n}: {'OK' if ok else 'WRONG'}  conjecture={d['conjecture']}  cite={d['cite']}  reason: {d['reason']}")
        return
    if a.seed not in DEBUG_SEEDS:
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only (83 kept intact)")
    if a.trace:
        print(json.dumps(counting_trace(a.seed), indent=1, default=str))
        return
    r = run(a.seed)
    v = r["verdict"]
    for t, d in v["by_type"].items():
        print(f"{t}:")
        for k in ("L1_in", "L1s_in", "L2_in", "L1_out", "L1s_out", "L2_out"):
            print(f"   {k:<8} right {d[k]['right']:>5} wrong {d[k]['wrong']:>5} abstain {d[k]['abstain']:>6} (missed {d[k]['missed']})")
    for k in ("J1", "J2", "J3", "J4", "J5", "J6", "J7", "J9"):
        print(f"{k} {'PASS' if v[k]['pass'] else 'FAIL'}  {v[k]}")
    print(f"J8 {'PASS' if r['J8'] else 'FAIL'}; reader mismatch {sum(s['reader_mismatch_dev'] for s in r['situations'])}; {r['seconds']} s")


if __name__ == "__main__":
    main()
