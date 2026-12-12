#!/usr/bin/env python
"""
Two-relation path mining, sandbox (logbook 199). Offline, 0 API call, development seeds 5 and 11 only.

Question (Khaled, 2026-12-12): can GrandNexus discover, among several typed and oriented two-relation paths, the one
that helps predict a third relation on new people?

Per seed a hidden rule "x r1 y, y r2 z (each forward or inverse) => x T z" is drawn; 10 development worlds (T told)
and 20 new-people worlds (T masked) are generated, each told sentence by sentence to boot(profile="living") (grammar
reader). The miner (grandnexus/memory/path_mining.py) reads the told facts back from each memory, chooses a body on
the development worlds, then its conjectures are scored on the new-people worlds. Controls: K1 best single link of the
chosen body, K2 shuffled worlds (targets permuted within each verb), K3 random body. Criteria P1-P4 in logbook 199.

  python -W ignore tools/path_mining.py --seed 5
  python -W ignore tools/path_mining.py --seed 11
  python -W ignore tools/path_mining.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from living_bench import DEBUG_SEEDS, NAMES                                                     # noqa: E402
from living_open import boot_grammar, sign_test                                                # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

VERBS = ["mentor", "train", "advise", "visit", "admire", "coach", "help", "invite", "call", "follow"]
THIRD = {v: v + "s" for v in VERBS}
THIRD.update({"coach": "coaches"})
N_PEOPLE, N_LINKS, P_RULE, NOISE, P_LEAK = 24, 30, 0.7, 0.3, 0.25
N_DEV, N_NEW = 10, 20
MIN_SUPPORT, T = 5, 0.3
RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"


# ---------------------------------------------------------------- worlds
def hidden_rule(seed: int) -> dict:
    rng = random.Random(seed * 7919 + 199)
    t, r1, r2, r3 = rng.sample(VERBS, 4)
    d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
    return {"target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3}


def _orient(d, a, b):
    return (a, b) if d == PM.FWD else (b, a)


def make_world(rule: dict, wseed: int) -> dict:
    """Returns {"people", "facts": [(verb, a, b)], "target": set of pairs}; facts include the target links."""
    rng = random.Random(wseed)
    people = [n.lower() for n in rng.sample(NAMES, N_PEOPLE)]
    pairs = [(a, b) for a in people for b in people if a != b]
    links = {}
    for v in VERBS:
        if v in (rule["target"], rule["decoy"]):
            continue
        links[v] = set(rng.sample(pairs, N_LINKS))
    r2_links = sorted(links[rule["r2"]])
    decoy = set(rng.sample(r2_links, N_LINKS // 2))
    while len(decoy) < N_LINKS:
        decoy.add(rng.choice(pairs))
    links[rule["decoy"]] = decoy
    idx = PM.LinkIndex([(v, a, b) for v, s in links.items() for a, b in s])
    body = (rule["r1"], rule["d1"], rule["r2"], rule["d2"])
    planted = {p for p in sorted(PM.body_pairs(idx, body)) if rng.random() < P_RULE}
    for x, z in sorted(planted):                       # direct first link, so K1 is not trivially zero
        if rng.random() < P_LEAK:
            links[rule["r1"]].add(_orient(rule["d1"], x, z))
    target = set(planted)
    n_noise = round(NOISE * len(planted))
    while len(target) < len(planted) + n_noise:
        target.add(rng.choice(pairs))
    links[rule["target"]] = target
    facts = sorted((v, a, b) for v, s in links.items() for a, b in s)
    return {"people": people, "facts": facts, "target": target}


def shuffle_world(world: dict, rng: random.Random) -> dict:
    """K2: per verb, the targets of its links permuted among those links (count per verb and out-degree kept)."""
    by_verb = {}
    for v, a, b in world["facts"]:
        by_verb.setdefault(v, []).append((a, b))
    out = []
    for v in sorted(by_verb):
        src = [a for a, _b in by_verb[v]]
        dst = [b for _a, b in by_verb[v]]
        for _ in range(1000):
            rng.shuffle(dst)
            new = list(zip(src, dst))
            if all(a != b for a, b in new) and len(set(new)) == len(new):
                break
        else:
            raise RuntimeError(f"shuffle failed for {v}")
        out += [(v, a, b) for a, b in new]
    return {"people": world["people"], "facts": sorted(out)}


def sentence(v: str, a: str, b: str) -> str:
    return f"{a.capitalize()} {THIRD[v]} {b.capitalize()}."


def question(v: str, a: str, b: str) -> str:
    return f"Does {a.capitalize()} {v} {b.capitalize()}?"


# ---------------------------------------------------------------- the memory
def tell_world(facts, target: str, mask: bool):
    gn = boot_grammar()
    gn.new_session()
    for v, a, b in facts:
        if mask and v == target:
            continue
        gn.tell(sentence(v, a, b))
    return gn


def told_facts(gn, people) -> list:
    """Positive binary facts between people, read back from the living memory (never from the generator)."""
    lm = gn.core_modules["living_memory"]
    ppl = set(people)
    out = []
    for it in lm.lab.items:
        if it[0] != "fact":
            continue
        m = PM_ATOM.match(it[1])
        if m and not m.group(1) and m.group(3) in ppl and m.group(4) in ppl:
            out.append((m.group(2), m.group(3), m.group(4)))
    return out


def _atom():
    from grandnexus.memory.living import ATOM
    return ATOM


PM_ATOM = _atom()


# ---------------------------------------------------------------- run
def run(seed: int, out_json: bool = True) -> dict:
    t0 = time.time()
    rule = hidden_rule(seed)
    tgt = rule["target"]
    planted = (rule["r1"], rule["d1"], rule["r2"], rule["d2"])
    dev = [make_world(rule, seed * 1000 + w + 900000) for w in range(N_DEV)]
    new = [make_world(rule, seed * 1000 + w + 950000) for w in range(N_NEW)]
    srng = random.Random(seed * 7919 + 1999)
    dev_sh = [shuffle_world(w, srng) for w in dev]
    new_sh = [shuffle_world(w, srng) for w in new]

    # development: told with T, read back from the memory
    dev_mem = []
    reader_mismatch = 0
    for w in dev:
        gn = tell_world(w["facts"], tgt, mask=False)
        facts = told_facts(gn, w["people"])
        reader_mismatch += len(set(facts) ^ set(w["facts"]))
        gn.shutdown()
        dev_mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
    rows = PM.mine(dev_mem, tgt, MIN_SUPPORT, T)
    proposed = [r for r in rows if r["proposed"]]
    chosen = proposed[0]["body"] if proposed else None
    rank_planted = next(i for i, r in enumerate(rows) if r["body"] == planted) + 1

    # K1: best single link among the chosen body's two verbs, pooled dev F1
    k1_cands = []
    if chosen:
        for v in sorted({chosen[0], chosen[2]}):
            for d in (PM.FWD, PM.INV):
                pred = set().union(*({(i, p) for p in PM.link_pairs(idx, v, d)} for i, (idx, _g) in enumerate(dev_mem)))
                gold = set().union(*({(i, p) for p in g} for i, (_idx, g) in enumerate(dev_mem)))
                k1_cands.append(((v, d), PM.f1(pred, gold)[0]))
        k1_cands.sort(key=lambda c: (-c[1], c[0]))
    k1 = k1_cands[0][0] if k1_cands else None
    # K3: random body with support >= 5 on dev
    pool = [r["body"] for r in rows if r["support"] >= MIN_SUPPORT]
    k3 = random.Random(seed * 7919 + 1990).choice(sorted(pool)) if pool else None

    # K2 on dev: rerun the miner on shuffled dev worlds
    dev_sh_mem = [(PM.LinkIndex(w["facts"]), PM.target_pairs(w["facts"], tgt)) for w in dev_sh]
    rows_sh = PM.mine(dev_sh_mem, tgt, MIN_SUPPORT, T)
    proposed_sh = [r for r in rows_sh if r["proposed"]]

    # new people: T masked in the memory; conjectures scored against the bench's gold
    per_world, p4_bad, p4_checked = [], 0, 0
    for wi, (w, wsh) in enumerate(zip(new, new_sh)):
        gn = tell_world(w["facts"], tgt, mask=True)
        facts = told_facts(gn, w["people"])
        assert not any(v == tgt for v, _a, _b in facts)
        idx = PM.LinkIndex(facts)
        gold = set(w["target"])
        pred = PM.body_pairs(idx, chosen) if chosen else set()
        probe = sorted(gold | pred)
        before = [gn.ask(question(tgt, a, b)) for a, b in probe]
        told_sample = random.Random(wseed_probe(seed, wi)).sample(sorted(facts), 30)
        before_told = [gn.ask(question(v, a, b)) for v, a, b in told_sample]
        conj = PM.conjectures(idx, chosen, tgt) if chosen else []           # the mining step, read-only
        after = [gn.ask(question(tgt, a, b)) for a, b in probe]
        after_told = [gn.ask(question(v, a, b)) for v, a, b in told_sample]
        p4_checked += len(probe) + len(told_sample)
        p4_bad += sum(x != "unknown" for x in before + after) + sum(x != "yes" for x in before_told + after_told)
        gn.shutdown()
        row = {"world": wi, "gold": len(gold), "conjectures": len(conj)}
        row["rule"] = PM.f1(pred, gold)
        row["k1"] = PM.f1(PM.link_pairs(idx, *k1), gold) if k1 else (0.0, 0.0, 0.0)
        row["k3"] = PM.f1(PM.body_pairs(idx, k3), gold) if k3 else (0.0, 0.0, 0.0)
        sh_idx = PM.LinkIndex([f for f in wsh["facts"] if f[0] != tgt])
        sh_gold = PM.target_pairs(wsh["facts"], tgt)
        row["rule_shuffled"] = PM.f1(PM.body_pairs(sh_idx, chosen), sh_gold) if chosen else (0.0, 0.0, 0.0)
        per_world.append(row)

    mean = lambda k: round(sum(r[k][0] for r in per_world) / len(per_world), 4)          # noqa: E731
    wins = lambda a, b: (sum(r[a][0] > r[b][0] for r in per_world), sum(r[a][0] < r[b][0] for r in per_world))  # noqa: E731
    w12, l12 = wins("rule", "k1")
    w3, l3 = wins("rule", "rule_shuffled")
    res = {
        "seed": seed, "rule": rule, "planted_body": describe(planted, tgt),
        "reader_mismatch_dev": reader_mismatch,
        "candidates": len(rows), "proposed": [dict(r, text=describe(r["body"], tgt)) for r in proposed],
        "planted_rank": rank_planted,
        "chosen": describe(chosen, tgt) if chosen else None,
        "top10": [dict(r, text=describe(r["body"], tgt)) for r in rows[:10]],
        "k1": k1, "k1_dev_f1": [(c[0], round(c[1], 4)) for c in k1_cands],
        "k3": describe(k3, tgt) if k3 else None,
        "shuffled_dev_proposed": [dict(r, text=describe(r["body"], tgt)) for r in proposed_sh],
        "shuffled_dev_top3": [dict(r, text=describe(r["body"], tgt)) for r in rows_sh[:3]],
        "new_people": per_world,
        "mean_f1": {k: mean(k) for k in ("rule", "k1", "k3", "rule_shuffled")},
        "mean_precision": {k: round(sum(r[k][1] for r in per_world) / len(per_world), 4) for k in ("rule", "k1", "k3", "rule_shuffled")},
        "mean_recall": {k: round(sum(r[k][2] for r in per_world) / len(per_world), 4) for k in ("rule", "k1", "k3", "rule_shuffled")},
        "rule_vs_k1": {"won": w12, "lost": l12, "p": sign_test(w12, l12)},
        "rule_vs_shuffled": {"won": w3, "lost": l3, "p": sign_test(w3, l3)},
        "p4": {"checked": p4_checked, "changed_or_not_unknown": p4_bad},
    }
    res["P1"] = chosen == planted
    res["P2"] = res["rule_vs_k1"]["p"] < 0.05 and w12 > l12 and res["mean_f1"]["rule"] - res["mean_f1"]["k1"] >= 0.10
    res["P3"] = not proposed_sh and res["mean_f1"]["rule_shuffled"] <= 0.15 and res["rule_vs_shuffled"]["p"] < 0.05 and w3 > l3
    res["P4"] = p4_bad == 0
    res["seconds"] = round(time.time() - t0, 1)
    if out_json:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        (RESULTS_DIR / f"path_mining_seed{seed}.json").write_text(json.dumps(res, indent=1, default=list), encoding="utf-8")
    return res


def wseed_probe(seed: int, wi: int) -> int:
    return seed * 1000 + wi + 970000


describe = PM.describe


# ---------------------------------------------------------------- the 2025 code
def _nx_from_engine(eng):
    """The graph the 2025 module expects, built from the engine's own dicts (its connector reads lists, logbook 199)."""
    import networkx as nx
    g = nx.MultiDiGraph()
    for nid, n in eng.nodes.items():
        g.add_node(nid, label=n.label)
    for eid, e in eng.edges.items():
        g.add_edge(e.source_id, e.target_id, key=eid, edge_id=eid, type=e.type)
    return g


def legacy_report(seed: int) -> dict:
    """(a) Dot's two defects on the 2025 signature; (b) the 2025 graph engine as neighbour index gives the same counts;
    (c) extract_frequent_subgraphs on one dev world."""
    import logging
    import networkx as nx
    logging.disable(logging.CRITICAL)
    from grandnexus.graph.graph_engine import InMemoryGraphEngine
    from grandnexus.graph.pattern_mining import PatternMiningModule
    out = {}
    pm = PatternMiningModule(InMemoryGraphEngine(use_networkx=False), use_networkx=False)
    pm.use_networkx = True

    def g(edges):
        h = nx.MultiDiGraph()
        for a, b in edges:
            h.add_node(a, label="Person")
            h.add_node(b, label="Person")
            h.add_edge(a, b, type="R")
        return h
    chain, star = g([("a", "b"), ("b", "c")]), g([("a", "b"), ("a", "c")])
    rev = g([("b", "a"), ("b", "c")])
    out["a_chain_vs_star_same_signature"] = pm._compute_subgraph_signature(chain) == pm._compute_subgraph_signature(star)
    out["a_chain_vs_reversed_same_signature"] = pm._compute_subgraph_signature(chain) == pm._compute_subgraph_signature(rev)
    # triangle: one occurrence per start node
    eng = InMemoryGraphEngine(use_networkx=True)
    for n in "abc":
        eng.add_node(node_id=n, label="Person")
    for a, b in [("a", "b"), ("b", "c"), ("c", "a")]:
        eng.add_edge(a, b, "R")
    pm2 = PatternMiningModule(eng, use_networkx=True)
    out["connector_nx_graph_built"] = pm2._nx_graph is not None
    try:
        pm2.extract_frequent_subgraphs(min_support=1, max_size=3, store_embeddings=False)
        out["connector_extract_runs"] = True
    except Exception as e:                       # noqa: BLE001  execute_query returns dicts keyed by id, not lists
        out["connector_extract_runs"] = f"{type(e).__name__}: {e}"
    pm2._nx_graph = _nx_from_engine(eng)         # adapter written here, the 2025 mining code then runs unchanged
    pats = pm2.extract_frequent_subgraphs(min_support=1, max_size=3, store_embeddings=False)
    tri = [p for p in pats if p.signature.endswith("S[3:3]")]
    out["a_triangle_occurrences"] = tri[0].support if tri else 0
    # typed two-link bodies: signatures of r1-r2 forward vs inverse orientations and vs r1-r3
    def typed(edges):
        h = nx.MultiDiGraph()
        for t, a, b in edges:
            h.add_node(a, label="Person")
            h.add_node(b, label="Person")
            h.add_edge(a, b, type=t)
        return h
    sigs = {
        "r1 fwd, r2 fwd": pm._compute_subgraph_signature(typed([("r1", "x", "y"), ("r2", "y", "z")])),
        "r1 inv, r2 fwd": pm._compute_subgraph_signature(typed([("r1", "y", "x"), ("r2", "y", "z")])),
        "r2 then r1": pm._compute_subgraph_signature(typed([("r2", "x", "y"), ("r1", "y", "z")])),
        "r1 fwd, r3 fwd": pm._compute_subgraph_signature(typed([("r1", "x", "y"), ("r3", "y", "z")])),
    }
    out["a_signatures"] = sigs
    out["a_distinct_signatures_of_4_bodies"] = len(set(sigs.values()))
    # (b) same counts through the 2025 graph engine
    rule = hidden_rule(seed)
    dev = [make_world(rule, seed * 1000 + w + 900000) for w in range(N_DEV)]
    plain = [(PM.LinkIndex(w["facts"]), PM.target_pairs(w["facts"], rule["target"])) for w in dev]
    legacy = [(PM.GraphEngineIndex(w["facts"]), PM.target_pairs(w["facts"], rule["target"])) for w in dev]
    rp = PM.mine(plain, rule["target"], MIN_SUPPORT, T)
    rl = PM.mine(legacy, rule["target"], MIN_SUPPORT, T)
    out["b_same_counts_324_bodies"] = [(r["body"], r["support"], r["counter"]) for r in rp] == \
                                      [(r["body"], r["support"], r["counter"]) for r in rl]
    out["b_bodies"] = len(rp)
    # (c) extract_frequent_subgraphs on dev world 0
    eng = InMemoryGraphEngine(use_networkx=True)
    w = dev[0]
    for p in w["people"]:
        eng.add_node(node_id=p, label="Person")
    for v, a, b in w["facts"]:
        eng.add_edge(a, b, v)
    import numpy as np
    np.random.seed(seed)
    pm3 = PatternMiningModule(eng, use_networkx=True)
    pm3._nx_graph = _nx_from_engine(eng)
    pats = pm3.extract_frequent_subgraphs(min_support=2, max_size=3, store_embeddings=False)
    out["c_patterns"] = len(pats)
    out["c_top5"] = [(p.signature, p.support) for p in pats[:5]]
    out["c_any_signature_names_order_or_orientation"] = any("->" in p.signature or "order" in p.signature for p in pats)
    return out


def selftest() -> None:
    # pairs counted once
    idx = PM.LinkIndex([("a", "x", "y1"), ("a", "x", "y2"), ("b", "y1", "z"), ("b", "y2", "z")])
    assert PM.body_pairs(idx, ("a", PM.FWD, "b", PM.FWD)) == {("x", "z")}, "two intermediates must give one pair"
    assert PM.body_pairs(idx, ("a", PM.INV, "b", PM.FWD)) == set()
    # orientation matters; a triangle gives each ordered pair once
    tri = PM.LinkIndex([("r", "a", "b"), ("r", "b", "c"), ("r", "c", "a")])
    assert PM.body_pairs(tri, ("r", PM.FWD, "r", PM.FWD)) == {("a", "c"), ("b", "a"), ("c", "b")}
    # counts
    s, c = PM.count([(idx, {("x", "z")})], ("a", PM.FWD, "b", PM.FWD))
    assert (s, c) == (1, 0)
    # shuffle keeps verb counts and out-degrees
    rule = hidden_rule(5)
    w = make_world(rule, 5 * 1000 + 900000)
    sh = shuffle_world(w, random.Random(1))
    from collections import Counter
    assert Counter(v for v, _a, _b in w["facts"]) == Counter(v for v, _a, _b in sh["facts"])
    assert Counter((v, a) for v, a, _b in w["facts"]) == Counter((v, a) for v, a, _b in sh["facts"])
    # the grammar reader reads every sentence back
    gn = tell_world(w["facts"][:60], rule["target"], mask=False)
    assert set(told_facts(gn, w["people"])) == set(w["facts"][:60])
    assert gn.ask(question(*w["facts"][0])) == "yes"
    gn.shutdown()
    print("ALL OK (selftest)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legacy", action="store_true", help="the 2025 code report (a-c)")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.seed not in DEBUG_SEEDS:
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only")
    if a.legacy:
        print(json.dumps(legacy_report(a.seed), indent=1, default=list))
        return
    r = run(a.seed)
    print(f"seed {a.seed}: hidden rule {r['planted_body']}  (decoy {r['rule']['decoy']})")
    print(f"reader mismatch on dev facts: {r['reader_mismatch_dev']}")
    print(f"{r['candidates']} bodies; proposed {len(r['proposed'])}; planted rank {r['planted_rank']}")
    for x in r["top10"][:6]:
        print(f"  {x['text']:<45} support {x['support']:>4} counter {x['counter']:>5} score {x['score']:.3f} {'PROPOSED' if x['proposed'] else ''}")
    print(f"chosen: {r['chosen']}")
    print(f"K1 single link: {r['k1']}  dev F1 {r['k1_dev_f1']}")
    print(f"K3 random body: {r['k3']}")
    print(f"shuffled dev: proposed {len(r['shuffled_dev_proposed'])}; top {[(x['text'], x['support'], x['counter'], round(x['score'], 3)) for x in r['shuffled_dev_top3']]}")
    print(f"new people mean F1 {r['mean_f1']}  precision {r['mean_precision']}  recall {r['mean_recall']}")
    print(f"rule vs K1 {r['rule_vs_k1']}  rule vs shuffled {r['rule_vs_shuffled']}")
    print(f"P4 {r['p4']}")
    for k in ("P1", "P2", "P3", "P4"):
        print(f"{k} {'PASS' if r[k] else 'FAIL'}")
    print(f"{r['seconds']} s")


if __name__ == "__main__":
    main()
