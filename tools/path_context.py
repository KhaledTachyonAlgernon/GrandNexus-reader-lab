#!/usr/bin/env python
"""
In which context does a two-link path predict a relation? Sandbox of logbook 205. Offline, 0 API call, development
seeds 5 and 11 only.

Per seed 12 situations (6 contextual: the rule works for one kind of source person and not for the other; 3 both;
3 neither), each with 10 development worlds (target told) and 10 held-out worlds with other people (target masked).
In both contexts each person's target out-degree and the target frequency follow the same law; only the pairing
differs. Learners: L1 contextual conjecture (grandnexus/memory/path_mining.contextual), L2 global rule (n°201),
L3 context only, L4 always abstain. Criteria K1-K8 in logbook 205.

  python -W ignore tools/path_context.py --seed 5
  python -W ignore tools/path_context.py --seed 5 --example
  python -W ignore tools/path_context.py --selftest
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

KINDS = ["pilot", "baker", "farmer", "nurse", "painter", "teacher"]
TYPES = ["contextual"] * 6 + ["both"] * 3 + ["neither"] * 3
N_DEV, N_HELD = 10, 10
RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"


def sign(w: int, l: int) -> float:
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


# ---------------------------------------------------------------- situations and worlds
def situations(seed: int) -> list:
    rng = random.Random(seed * 7919 + 205)
    out, seen = [], set()
    for typ in TYPES:
        while True:
            t, r1, r2, r3 = rng.sample(B.VERBS, 4)
            d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
            if (t, r1, d1, r2, d2) not in seen:
                seen.add((t, r1, d1, r2, d2))
                break
        pair = rng.sample(KINDS, 2)
        works = {"contextual": [rng.choice(pair)], "both": list(pair), "neither": []}[typ]
        out.append({"type": typ, "target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3,
                    "kinds": pair, "works": works})
    return out


def make_world(sit: dict, wseed: int) -> dict:
    rng = random.Random(wseed)
    people = [n.lower() for n in rng.sample(NAMES, B.N_PEOPLE)]
    order = people[:]
    rng.shuffle(order)
    kinds = {p: sit["kinds"][i % 2] for i, p in enumerate(order)}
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
    bp = PM.body_pairs(idx, (sit["r1"], sit["d1"], sit["r2"], sit["d2"]))
    target = set()
    for x in sorted(people):
        kept = [(a, z) for a, z in sorted(bp) if a == x and rng.random() < B.P_RULE]
        if kinds[x] in sit["works"]:
            target |= set(kept)
        else:                                          # same count, random targets: activity kept, pairing lost
            others = [z for z in sorted(people) if z != x]
            target |= {(x, z) for z in rng.sample(others, len(kept))}
    n_noise = round(B.NOISE * len(target))
    base = len(target)
    while len(target) < base + n_noise:
        target.add(rng.choice(pairs))
    links[sit["target"]] = target
    facts = sorted((v, a, b) for v, s in links.items() for a, b in s)
    return {"people": people, "kinds": kinds, "facts": facts, "target": target}


def sentence_kind(p: str, k: str) -> str:
    return f"{p.capitalize()} is a {k}."


def tell(world: dict, target: str, mask: bool):
    gn = B.boot_grammar()
    gn.new_session()
    for p in sorted(world["kinds"]):
        gn.tell(sentence_kind(p, world["kinds"][p]))
    for v, a, b in world["facts"]:
        if mask and v == target:
            continue
        gn.tell(B.sentence(v, a, b))
    return gn


def told_kinds(gn, people) -> dict:
    lm = gn.core_modules["living_memory"]
    out = {}
    for it in lm.lab.items:
        m = B.PM_ATOM.match(it[1]) if it[0] == "fact" else None
        if m and not m.group(1) and m.group(2) == "is" and m.group(3) in people and m.group(4) in KINDS:
            out[m.group(3)] = m.group(4)
    return out


# ---------------------------------------------------------------- one situation
def run_situation(seed: int, si: int, sit: dict) -> dict:
    tgt = sit["target"]
    dev = [make_world(sit, seed * 100000 + si * 1000 + w + 2500) for w in range(N_DEV)]
    held = [make_world(sit, seed * 100000 + si * 1000 + w + 2700) for w in range(N_HELD)]
    mem, kinds_list, mismatch = [], [], 0
    for w in dev:
        gn = tell(w, tgt, mask=False)
        facts = B.told_facts(gn, w["people"])
        ks = told_kinds(gn, w["people"])
        gn.shutdown()
        mismatch += len(set(facts) ^ set(w["facts"])) + sum(ks.get(p) != k for p, k in w["kinds"].items())
        mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
        kinds_list.append(ks)
    rule = PM.contextual(mem, kinds_list, tgt, B.MIN_SUPPORT, B.T)
    rows = PM.mine(mem, tgt, B.MIN_SUPPORT, B.T)
    glob = next((r["body"] for r in rows if r["proposed"]), None)
    # L3: the kind of source with the higher development target rate
    rate = {}
    for (idx, gold), ks in zip(mem, kinds_list):
        for k in sit["kinds"]:
            n = sum(1 for p in ks if ks[p] == k) * (B.N_PEOPLE - 1)
            rate.setdefault(k, [0, 0])
            rate[k][0] += sum(1 for a, _b in gold if ks.get(a) == k)
            rate[k][1] += n
    l3_kind = max(sit["kinds"], key=lambda k: (rate[k][0] / rate[k][1], k))
    per, k8_bad, k8_checked, example = [], 0, 0, None
    for wi, w in enumerate(held):
        gn = tell(w, tgt, mask=True)
        facts = B.told_facts(gn, w["people"])
        ks = told_kinds(gn, w["people"])
        assert not any(v == tgt for v, _a, _b in facts)
        idx = PM.LinkIndex(facts)
        gold = set(w["target"])
        cc = PM.contextual_conjectures(idx, ks, rule)
        l1 = {p for p, d in cc.items() if d["conjecture"]}
        l2 = PM.body_pairs(idx, glob) if glob else set()
        lrng = random.Random(seed * 100000 + si * 1000 + wi + 2900)
        pool = sorted((a, b) for a in w["people"] for b in w["people"] if a != b and ks.get(a) == l3_kind)
        l3 = set(lrng.sample(pool, min(len(l1), len(pool))))
        probe = sorted(gold | l1 | l2)
        sample = random.Random(seed * 100000 + si * 1000 + wi + 2950).sample(sorted(facts), 30)
        before = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        after = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        n = len(probe)
        k8_checked += len(before)
        k8_bad += sum(x != "unknown" for x in before[:n] + after[:n]) + sum(x != "yes" for x in before[n:] + after[n:])
        gn.shutdown()
        row = {"world": wi}
        for name, pred in (("L1", l1), ("L2", l2), ("L3", l3), ("L4", set())):
            for ctx in sit["kinds"]:
                dom = "in" if ctx in sit["works"] else "out"
                g = {p for p in gold if ks.get(p[0]) == ctx}
                pr = {p for p in pred if ks.get(p[0]) == ctx}
                npairs = sum(1 for p in w["people"] if ks.get(p) == ctx) * (B.N_PEOPLE - 1)
                row[f"{name}_{dom}_{ctx}"] = {"right": len(pr & g), "wrong": len(pr - g), "abstain": npairs - len(pr),
                                              "missed": len(g - pr)}
        row["comparability"] = {ctx: {"input_out_degree": sum(1 for v, a, _b in facts if ks.get(a) == ctx) / 12,
                                      "target_out_degree": sum(1 for a, _b in gold if ks.get(a) == ctx) / 12}
                                for ctx in sit["kinds"]}
        per.append(row)
        if example is None and sit["type"] == "contextual":
            stopped = [(p, d) for p, d in sorted(cc.items()) if not d["conjecture"] and d["stopped_by"]
                       and p in l2 and p not in gold]
            kept = [(p, d) for p, d in sorted(cc.items()) if d["conjecture"] and p in gold]
            if stopped and kept:
                example = {"world": wi, "kinds": {p: ks[p] for p in {stopped[0][0][0], stopped[0][0][1], kept[0][0][0], kept[0][0][1],
                                                                       *stopped[0][1]["via"], *kept[0][1]["via"]}},
                           "stopped": [stopped[0][0], stopped[0][1]], "kept": [kept[0][0], kept[0][1]]}
    return {"situation": si, "type": sit["type"], "sit": sit, "reader_mismatch_dev": mismatch,
            "global_body": PM.describe(glob, tgt) if glob else None,
            "contextual": None if rule is None else {"body": PM.describe(rule["body"], tgt), "planted": rule["body"] == (sit["r1"], sit["d1"], sit["r2"], sit["d2"]),
                                                     "proposed": rule["proposed"], "excluded": rule["excluded"], "table": rule["table"]},
            "l3_kind": l3_kind, "worlds": per, "k8": {"checked": k8_checked, "bad": k8_bad}, "example": example}


# ---------------------------------------------------------------- verdict
def totals(sits, learner: str, dom: str) -> dict:
    t = {"right": 0, "wrong": 0, "abstain": 0, "missed": 0}
    for s in sits:
        for w in s["worlds"]:
            for k, v in w.items():
                if k.startswith(f"{learner}_{dom}_"):
                    for f in t:
                        t[f] += v[f]
    return t


def net_by_world(sits, learner: str) -> list:
    out = []
    for s in sits:
        for w in s["worlds"]:
            out.append(sum(v["right"] - v["wrong"] for k, v in w.items() if k.startswith(learner + "_")))
    return out


def verdict(res: list) -> dict:
    C = [s for s in res if s["type"] == "contextual"]
    Bo = [s for s in res if s["type"] == "both"]
    Ne = [s for s in res if s["type"] == "neither"]
    out = {"by_context": {}}
    for name, grp in (("contextual", C), ("both", Bo), ("neither", Ne)):
        out["by_context"][name] = {f"{L}_{d}": totals(grp, L, d) for L in ("L1", "L2", "L3", "L4") for d in ("in", "out")}
    bc = out["by_context"]["contextual"]
    out["K1"] = {"L1_wrong_out": bc["L1_out"]["wrong"], "L2_wrong_out": bc["L2_out"]["wrong"]}
    out["K1"]["pass"] = bc["L1_out"]["wrong"] <= 0.25 * bc["L2_out"]["wrong"]
    out["K2"] = {"L1_right_in": bc["L1_in"]["right"], "L2_right_in": bc["L2_in"]["right"]}
    out["K2"]["pass"] = bc["L1_in"]["right"] >= 0.90 * bc["L2_in"]["right"]
    n1, n2, n3 = net_by_world(C, "L1"), net_by_world(C, "L2"), net_by_world(C, "L3")
    w, l = sum(a > b for a, b in zip(n1, n2)), sum(a < b for a, b in zip(n1, n2))
    out["K3"] = {"won": w, "lost": l, "p": sign(w, l), "pass": w > l and sign(w, l) < 0.05}
    bb = out["by_context"]["both"]
    r1, r2 = bb["L1_in"]["right"], bb["L2_in"]["right"]
    e1, e2 = bb["L1_in"]["wrong"], bb["L2_in"]["wrong"]
    out["K4"] = {"L1_right": r1, "L2_right": r2, "L1_wrong": e1, "L2_wrong": e2,
                 "pass": r1 >= 0.90 * r2 and e1 <= 1.10 * e2}
    silent = sum(1 for s in Ne if all(v["right"] + v["wrong"] == 0 for w in s["worlds"] for k, v in w.items() if k.startswith("L1_")))
    bn = out["by_context"]["neither"]
    out["K5"] = {"silent_situations": silent, "of": len(Ne), "L1_wrong": bn["L1_out"]["wrong"], "L2_wrong": bn["L2_out"]["wrong"],
                 "pass": silent >= 2 and bn["L1_out"]["wrong"] <= bn["L2_out"]["wrong"]}
    w3, l3 = sum(a > b for a, b in zip(n1, n3)), sum(a < b for a, b in zip(n1, n3))
    out["K6"] = {"won": w3, "lost": l3, "p": sign(w3, l3), "pass": w3 > l3 and sign(w3, l3) < 0.05}
    exact = 0
    for s in C:
        bad = [k for k in s["sit"]["kinds"] if k not in s["sit"]["works"]][0]
        if s["contextual"] and [tuple(e) if isinstance(e, list) else e for e in s["contextual"]["excluded"]] == [("x", bad)]:
            exact += 1
    out["K7"] = {"exact": exact, "of": len(C), "pass": exact >= 5}
    kc = sum(s["k8"]["checked"] for s in res)
    kb = sum(s["k8"]["bad"] for s in res)
    out["K8"] = {"checked": kc, "bad": kb, "pass": kb == 0}
    out["comparability"] = {}
    for s in C:
        for ctx in s["sit"]["kinds"]:
            dom = "in" if ctx in s["sit"]["works"] else "out"
            a = out["comparability"].setdefault(dom, {"input_out_degree": [], "target_out_degree": []})
            for w in s["worlds"]:
                for f in a:
                    a[f].append(w["comparability"][ctx][f])
    for dom, a in out["comparability"].items():
        for f in list(a):
            a[f] = round(sum(a[f]) / len(a[f]), 3)
    return out


def run(seed: int) -> dict:
    t0 = time.time()
    res = []
    for si, sit in enumerate(situations(seed)):
        res.append(run_situation(seed, si, sit))
        print(f"  situation {si + 1}/{len(TYPES)} ({sit['type']}) {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    out = {"seed": seed, "verdict": verdict(res), "situations": res, "seconds": round(time.time() - t0, 1)}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_context_seed{seed}.json").write_text(json.dumps(out, indent=1, default=list), encoding="utf-8")
    return out


def selftest() -> None:
    sits = situations(5)
    assert [s["type"] for s in sits] == TYPES
    s = sits[0]
    w = make_world(s, 123)
    assert sum(1 for k in w["kinds"].values() if k == s["kinds"][0]) == 12
    rule = {"body": ("a", PM.FWD, "b", PM.FWD), "target": "t", "proposed": [("x", "k1")], "excluded": [("x", "k2")]}
    idx = PM.LinkIndex([("a", "p", "q"), ("b", "q", "r"), ("a", "s", "q")])
    cc = PM.contextual_conjectures(idx, {"p": "k1", "s": "k2", "q": "k1", "r": "k1"}, rule)
    assert cc[("p", "r")]["conjecture"] and not cc[("s", "r")]["conjecture"] and cc[("s", "r")]["stopped_by"] == [("x", "k2")]
    gn = tell(w, s["target"], mask=False)
    assert told_kinds(gn, w["people"]) == w["kinds"]
    gn.shutdown()
    print("ALL OK (selftest)")


def show_example(r: dict) -> None:
    for s in r["situations"]:
        ex = s["example"]
        if not ex:
            continue
        c = s["contextual"]
        print(f"situation {s['situation']} (contextual), rule learnt: {c['body']}")
        print(f"  proposed scopes {c['proposed']}  excluded scopes {c['excluded']}")
        for row in c["table"]:
            print(f"   scope {str(row['scope']):<22} support {row['support']:>4} counter {row['counter']:>4} "
                  f"Wilson [{row['lower']:.2f}, {row['upper']:.2f}]{'  PROPOSED' if row['proposed'] else ''}{'  EXCLUDED' if row['excluded'] else ''}")
        print(f"  held-out world {ex['world']}, kinds {ex['kinds']}")
        print(f"  conjectured: {ex['kept'][0]} via {ex['kept'][1]['via']} inside {ex['kept'][1]['inside']} (masked link present)")
        print(f"  held back:   {ex['stopped'][0]} via {ex['stopped'][1]['via']} stopped by {ex['stopped'][1]['stopped_by']} "
              f"(the global rule says yes; masked link absent)")
        return


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--example", action="store_true", help="print a readable decision from the archived result")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.seed not in DEBUG_SEEDS:
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only")
    if a.example:
        show_example(json.loads((RESULTS_DIR / f"path_context_seed{a.seed}.json").read_text(encoding="utf-8")))
        return
    r = run(a.seed)
    v = r["verdict"]
    for grp, d in v["by_context"].items():
        print(f"{grp}:")
        for k in ("L1_in", "L2_in", "L3_in", "L4_in", "L1_out", "L2_out", "L3_out", "L4_out"):
            if d[k]["right"] + d[k]["wrong"] + d[k]["abstain"]:
                print(f"   {k:<7} right {d[k]['right']:>5} wrong {d[k]['wrong']:>5} abstain {d[k]['abstain']:>6} (missed {d[k]['missed']})")
    print(f"comparability (contextual situations): {v['comparability']}")
    for k in ("K1", "K2", "K3", "K4", "K5", "K6", "K7", "K8"):
        print(f"{k} {'PASS' if v[k]['pass'] else 'FAIL'}  {v[k]}")
    print(f"reader mismatch {sum(s['reader_mismatch_dev'] for s in r['situations'])}; {r['seconds']} s")


if __name__ == "__main__":
    main()
