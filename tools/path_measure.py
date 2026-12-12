#!/usr/bin/env python
"""
Shared intermediate vs individual activity: pre-registered measurement of logbook 201 (PROPOSED). Offline, 0 API call.

Question: does the fact that the two links pass through the SAME intermediate help predict the right pair, beyond
the activity of each person and beyond the best isolated link?

20 distinct hidden rules; per rule 10 development worlds and 10 held-out worlds (other people); two variants on the
same worlds: V0 no input link added from the target (primary), V1 n°199's leak. Per rule, frozen on the dev worlds:
the miner's body (grandnexus/memory/path_mining.py), K1 best isolated link, D degree predictor. Held-out: input graph
intact, predictions frozen; main control = gold target links shuffled with every person's target in- and out-degree
kept (20 shuffles per world). Criteria S1-S6 in logbook 201.

  python -W ignore tools/path_measure.py --seed 5                 # development (bench check)
  python -W ignore tools/path_measure.py --seed 79 --dry-run      # counts, content sha, time estimate
  python -W ignore tools/path_measure.py --seed 79 --expect-sha <sha>   # the measurement, after Khaled's approval
  python -W ignore tools/path_measure.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import sys
import time
from math import comb

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from living_bench import DEBUG_SEEDS, NAMES, USED_SEEDS                                         # noqa: E402
import path_mining as B                                                                         # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

N_RULES, N_DEV, N_HELD, N_TSHUF = 20, 10, 10, 20
G = 0.15
RESERVED = (67,)
VARIANTS = ("V0_no_leak", "V1_leak")
RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"


# ---------------------------------------------------------------- rules and worlds
def draw_rules(seed: int) -> list:
    rng = random.Random(seed * 7919 + 201)
    out, seen = [], set()
    while len(out) < N_RULES:
        t, r1, r2, r3 = rng.sample(B.VERBS, 4)
        d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
        key = (t, r1, d1, r2, d2)
        if key in seen:
            continue
        seen.add(key)
        out.append({"target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3})
    return out


def make_world(rule: dict, wseed: int, leak: bool, activity_only: bool = False) -> dict:
    """n°199's generator; the leak draws are made in both variants so the worlds stay paired.
    activity_only (bench check, never measured): the same number of target links, drawn with weight deg(x) x deg(z)
    on the body's end sides, with no shared intermediate: the criterion must FAIL there."""
    rng = random.Random(wseed)
    people = [n.lower() for n in rng.sample(NAMES, B.N_PEOPLE)]
    pairs = [(a, b) for a in people for b in people if a != b]
    links = {}
    for v in B.VERBS:
        if v in (rule["target"], rule["decoy"]):
            continue
        links[v] = set(rng.sample(pairs, B.N_LINKS))
    decoy = set(rng.sample(sorted(links[rule["r2"]]), B.N_LINKS // 2))
    while len(decoy) < B.N_LINKS:
        decoy.add(rng.choice(pairs))
    links[rule["decoy"]] = decoy
    idx = PM.LinkIndex([(v, a, b) for v, s in links.items() for a, b in s])
    body = (rule["r1"], rule["d1"], rule["r2"], rule["d2"])
    planted = {p for p in sorted(PM.body_pairs(idx, body)) if rng.random() < B.P_RULE}
    for x, z in sorted(planted):
        if rng.random() < B.P_LEAK and leak:
            links[rule["r1"]].add(B._orient(rule["d1"], x, z))
    if activity_only:
        d = degrees([(v, a, b) for v, s in links.items() for a, b in s])
        sx = (rule["r1"], "out" if rule["d1"] == PM.FWD else "in")
        sz = (rule["r2"], "in" if rule["d2"] == PM.FWD else "out")
        weights = {(x, z): d.get((x, *sx), 0) * d.get((z, *sz), 0) for x, z in pairs}
        n_planted, planted = len(planted), set()
        cands = [p for p in pairs if weights[p] > 0]
        while len(planted) < min(n_planted, len(cands)):
            planted.add(rng.choices(cands, weights=[weights[p] for p in cands])[0])
    target = set(planted)
    n_noise = round(B.NOISE * len(planted))
    while len(target) < len(planted) + n_noise:
        target.add(rng.choice(pairs))
    links[rule["target"]] = target
    return {"people": people, "facts": sorted((v, a, b) for v, s in links.items() for a, b in s), "target": target}


def worlds_of(seed: int, rules: list, leak: bool, activity_only: bool = False):
    dev = [[make_world(r, seed * 100000 + ri * 1000 + w + 500, leak, activity_only) for w in range(N_DEV)] for ri, r in enumerate(rules)]
    held = [[make_world(r, seed * 100000 + ri * 1000 + w + 700, leak, activity_only) for w in range(N_HELD)] for ri, r in enumerate(rules)]
    return dev, held


def content_sha(seed: int) -> tuple:
    rules = draw_rules(seed)
    h = hashlib.sha256(json.dumps(rules, sort_keys=True).encode())
    counts = {}
    for v, leak in zip(VARIANTS, (False, True)):
        dev, held = worlds_of(seed, rules, leak)
        nf = ng = 0
        for group in (dev, held):
            for ws in group:
                for w in ws:
                    h.update(json.dumps(w["facts"]).encode())
                    nf += len(w["facts"])
                    ng += len(w["target"])
        counts[v] = {"facts": nf, "target_links": ng}
    return h.hexdigest()[:16], rules, counts


# ---------------------------------------------------------------- controls
def shuffle_targets(pairs: set, rng: random.Random, sweeps: int = 20) -> set:
    """Targets of the links permuted among them by random swaps (x->b, y->d becomes x->d, y->b), accepted only when no
    self-link or duplicate appears: every person keeps its in- and out-degree. sweeps x |links| swap attempts."""
    edges = sorted(pairs)
    have = set(edges)
    for _ in range(sweeps * len(edges)):
        i, j = rng.randrange(len(edges)), rng.randrange(len(edges))
        (a, b), (c, d) = edges[i], edges[j]
        if i == j or a == d or c == b or (a, d) in have or (c, b) in have:
            continue
        have -= {(a, b), (c, d)}
        have |= {(a, d), (c, b)}
        edges[i], edges[j] = (a, d), (c, b)
    return set(edges)


def shuffle_degrees(world: dict, rng: random.Random) -> dict:
    """K2a (n°200's shuffle, by swaps): per verb, each person keeps its in- and out-degree."""
    by = {}
    for v, a, b in world["facts"]:
        by.setdefault(v, set()).add((a, b))
    return {"people": world["people"], "facts": sorted((v, a, b) for v in sorted(by) for a, b in shuffle_targets(by[v], rng))}


def shuffle_counts_only(world: dict, rng: random.Random) -> dict:
    """K2b: only the number of links per verb kept."""
    pairs = [(a, b) for a in world["people"] for b in world["people"] if a != b]
    by = {}
    for v, _a, _b in world["facts"]:
        by[v] = by.get(v, 0) + 1
    return {"people": world["people"], "facts": sorted((v, a, b) for v in sorted(by) for a, b in rng.sample(pairs, by[v]))}


def degrees(facts) -> dict:
    d = {}
    for v, a, b in facts:
        d[(a, v, "out")] = d.get((a, v, "out"), 0) + 1
        d[(b, v, "in")] = d.get((b, v, "in"), 0) + 1
        d[(a, "*", "out")] = d.get((a, "*", "out"), 0) + 1
        d[(b, "*", "in")] = d.get((b, "*", "in"), 0) + 1
    return d


def degree_top(people, facts, combo, k: int, rng: random.Random) -> set:
    """D: the k pairs with the largest deg(x; a) x deg(z; b), ties in a seeded order. Sees input links only."""
    (va, da), (vb, db) = combo
    d = degrees(facts)
    order = {p: rng.random() for p in people}
    pairs = [(x, z) for x in people for z in people if x != z]
    pairs.sort(key=lambda p: (-(d.get((p[0], va, da), 0) * d.get((p[1], vb, db), 0)), order[p[0]], order[p[1]]))
    return set(pairs[:k])


def sign(w: int, l: int) -> float:
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


# ---------------------------------------------------------------- one rule
def input_facts(facts, target):
    return [f for f in facts if f[0] != target]


def run_rule(seed: int, ri: int, rule: dict, dev: list, held: list, strict_check: bool = True) -> dict:
    tgt = rule["target"]
    planted = (rule["r1"], rule["d1"], rule["r2"], rule["d2"])
    dev_mem, dev_facts = [], []
    for w in dev:
        gn = B.tell_world(w["facts"], tgt, mask=False)
        facts = B.told_facts(gn, w["people"])
        gn.shutdown()
        dev_facts.append(facts)
        dev_mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
    rows = PM.mine(dev_mem, tgt, B.MIN_SUPPORT, B.T)
    proposed = [r for r in rows if r["proposed"]]
    chosen = proposed[0]["body"] if proposed else None
    dev_in = [PM.LinkIndex(input_facts(f, tgt)) for f in dev_facts]
    gold_dev = [g for _i, g in dev_mem]
    pred_dev = [PM.body_pairs(i, chosen) if chosen else set() for i in dev_in]

    def pooled(preds):
        P = {(i, p) for i, s in enumerate(preds) for p in s}
        Gd = {(i, p) for i, s in enumerate(gold_dev) for p in s}
        return PM.f1(P, Gd)[0]
    # K1: the chosen body's two verbs, both orientations
    k1 = None
    if chosen:
        c = [((v, d), pooled([PM.link_pairs(i, v, d) for i in dev_in])) for v in sorted({chosen[0], chosen[2]}) for d in (PM.FWD, PM.INV)]
        k1 = sorted(c, key=lambda x: (-x[1], x[0]))[0][0]
    # best isolated link among all 18 (reported)
    verbs_in = sorted({v for f in dev_facts for v, _a, _b in f} - {tgt})
    c18 = [((v, d), pooled([PM.link_pairs(i, v, d) for i in dev_in])) for v in verbs_in for d in (PM.FWD, PM.INV)]
    k18 = sorted(c18, key=lambda x: (-x[1], x[0]))[0][0]
    # D: degree product, 324 combinations, k = the body's count per world
    sides = [(v, d) for v in verbs_in for d in ("out", "in")]
    drng = lambda wi, tag: random.Random(seed * 100000 + ri * 1000 + wi + tag)                   # noqa: E731
    best_d, best_f = None, -1.0
    if chosen:
        for a in sides:
            for b in sides:
                preds = [degree_top(dev[wi]["people"], input_facts(dev_facts[wi], tgt), (a, b), len(pred_dev[wi]), drng(wi, 800))
                         for wi in range(len(dev))]
                f = pooled(preds)
                if f > best_f + 1e-12:
                    best_d, best_f = (a, b), f
    k3_pool = sorted(r["body"] for r in rows if r["support"] >= B.MIN_SUPPORT)
    k3 = random.Random(seed * 7919 + 2010 + ri).choice(k3_pool) if k3_pool else None
    # (i) the miner learning on shuffled dev worlds (n°200's two shuffles)
    srng = random.Random(seed * 100000 + ri * 1000 + 990)
    learn_sh = {}
    for name, fn in (("K2a", lambda w: shuffle_degrees(w, srng)), ("K2b", lambda w: shuffle_counts_only(w, srng))):
        mem = []
        for w in dev:
            sw = fn(w)
            mem.append((PM.LinkIndex(sw["facts"]), PM.target_pairs(sw["facts"], tgt)))
        rs = PM.mine(mem, tgt, B.MIN_SUPPORT, B.T)
        learn_sh[name] = {"proposed": sum(r["proposed"] for r in rs), "best_score": round(rs[0]["score"], 4)}
    # held-out
    per, s6_bad, s6_checked = [], 0, 0
    for wi, w in enumerate(held):
        gn = B.tell_world(w["facts"], tgt, mask=True)
        facts = B.told_facts(gn, w["people"])
        assert not any(v == tgt for v, _a, _b in facts)
        idx = PM.LinkIndex(facts)
        gold = set(w["target"])
        pred = PM.body_pairs(idx, chosen) if chosen else set()
        if strict_check:
            probe = sorted(gold | pred)
            sample = random.Random(seed * 100000 + ri * 1000 + wi + 850).sample(sorted(facts), 30)
            before = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
            PM.conjectures(idx, chosen, tgt) if chosen else None                             # the mining step, read-only
            after = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
            n = len(probe)
            s6_checked += len(before)
            s6_bad += sum(x != "unknown" for x in before[:n] + after[:n]) + sum(x != "yes" for x in before[n:] + after[n:])
        gn.shutdown()
        trng = random.Random(seed * 100000 + ri * 1000 + wi + 900)
        tsh = [PM.f1(pred, shuffle_targets(gold, trng))[0] for _ in range(N_TSHUF)]
        row = {"rule": ri, "world": wi, "gold": len(gold), "pred": len(pred)}
        row["body"] = PM.f1(pred, gold)[0]
        row["tshuf"] = sum(tsh) / len(tsh)
        row["D"] = PM.f1(degree_top(w["people"], facts, best_d, len(pred), drng(wi, 600)), gold)[0] if best_d else 0.0
        row["D_total"] = PM.f1(degree_top(w["people"], facts, (("*", "out"), ("*", "in")), len(pred), drng(wi, 650)), gold)[0]
        row["K1"] = PM.f1(PM.link_pairs(idx, *k1), gold)[0] if k1 else 0.0
        row["K18"] = PM.f1(PM.link_pairs(idx, *k18), gold)[0]
        row["K3"] = PM.f1(PM.body_pairs(idx, k3), gold)[0] if k3 else 0.0
        hrng = random.Random(seed * 100000 + ri * 1000 + wi + 950)
        for name, sw in (("K2a", shuffle_degrees(w, hrng)), ("K2b", shuffle_counts_only(w, hrng))):
            si = PM.LinkIndex(input_facts(sw["facts"], tgt))
            row[name] = PM.f1(PM.body_pairs(si, chosen), PM.target_pairs(sw["facts"], tgt))[0] if chosen else 0.0
        per.append(row)
    return {"rule": ri, "planted_found": chosen == planted, "proposed": len(proposed),
            "chosen": PM.describe(chosen, tgt) if chosen else None, "planted": PM.describe(planted, tgt),
            "K1": k1, "K18": k18, "D": best_d, "D_dev_f1": round(best_f, 4), "K3": PM.describe(k3, tgt) if k3 else None,
            "learn_on_shuffled": learn_sh, "worlds": per, "s6": {"checked": s6_checked, "bad": s6_bad}}


# ---------------------------------------------------------------- verdict
def verdict(rule_rows: list) -> dict:
    """S1-S6 of logbook 201 as amended by logbook 203."""
    W = [w for r in rule_rows for w in r["worlds"]]
    mean = lambda xs: sum(xs) / len(xs) if xs else 0.0                                         # noqa: E731

    def comp(a_minus_b):
        """Logbook 203: per-rule mean gain over its held-out worlds; sign test over the rules; global mean gain."""
        gains = [mean([a_minus_b(w) for w in r["worlds"]]) for r in rule_rows]
        won, lost = sum(g > 0 for g in gains), sum(g < 0 for g in gains)
        ds = [a_minus_b(w) for w in W]
        return {"mean_gain": round(mean(ds), 4), "rule_gains": [round(g, 4) for g in gains],
                "rules_won": won, "rules_lost": lost, "rules_tied": len(gains) - won - lost, "p": sign(won, lost),
                "rules_with_gain_ge_G": [i for i, g in enumerate(gains) if g >= G],
                "worlds_won": sum(d > 0 for d in ds), "worlds_lost": sum(d < 0 for d in ds)}
    out = {"worlds": len(W), "rules": len(rule_rows)}
    out["S1_planted_found"] = sum(r["planted_found"] for r in rule_rows)
    out["S2_vs_target_shuffle"] = comp(lambda w: w["body"] - w["tshuf"])
    out["S3_vs_D"] = comp(lambda w: w["body"] - w["D"])
    out["S4_vs_K1"] = comp(lambda w: w["body"] - w["K1"])
    out["mean_f1"] = {k: round(mean([w[k] for w in W]), 4) for k in ("body", "tshuf", "D", "D_total", "K1", "K18", "K3", "K2a", "K2b")}
    out["historical_bar_0.15"] = {k: out["mean_f1"][k] <= 0.15 for k in ("K2a", "K2b")}
    out["learn_on_shuffled"] = {k: {"rule_sets_with_a_proposal": sum(r["learn_on_shuffled"][k]["proposed"] > 0 for r in rule_rows),
                                    "rules_proposed": sum(r["learn_on_shuffled"][k]["proposed"] for r in rule_rows),
                                    "max_best_score": max(r["learn_on_shuffled"][k]["best_score"] for r in rule_rows)}
                                for k in ("K2a", "K2b")}
    s6c = sum(r["s6"]["checked"] for r in rule_rows)
    s6b = sum(r["s6"]["bad"] for r in rule_rows)
    out["S6_strict"] = {"checked": s6c, "bad": s6b}
    ok = lambda c: c["mean_gain"] >= G and c["p"] < 0.05 and c["rules_won"] > c["rules_lost"]    # noqa: E731
    out["S1"] = out["S1_planted_found"] >= 18
    out["S2"] = ok(out["S2_vs_target_shuffle"])
    out["S3"] = ok(out["S3_vs_D"])
    out["S4"] = ok(out["S4_vs_K1"])
    sets = [set(out[k]["rules_with_gain_ge_G"]) for k in ("S2_vs_target_shuffle", "S3_vs_D", "S4_vs_K1")]
    out["S5_counts"] = {"all_three": len(sets[0] & sets[1] & sets[2]), "vs_target_shuffle": len(sets[0]),
                        "vs_D": len(sets[1]), "vs_K1": len(sets[2])}
    out["S5"] = out["S5_counts"]["all_three"] >= 16
    out["S6"] = s6b == 0
    out["ESTABLISHED"] = all(out[k] for k in ("S1", "S2", "S3", "S4", "S5", "S6"))
    return out


def run(seed: int, rules_limit: int | None = None, activity_only: bool = False) -> dict:
    t0 = time.time()
    sha, rules, counts = content_sha(seed)
    rules_run = rules[:rules_limit] if rules_limit else rules
    res = {"seed": seed, "content_sha": sha, "counts": counts, "G": G, "variants": {}}
    for v, leak in zip(VARIANTS, (False, True)):
        if activity_only and leak:
            continue
        dev, held = worlds_of(seed, rules, leak, activity_only)
        rr = []
        for ri, rule in enumerate(rules_run):
            rr.append(run_rule(seed, ri, rule, dev[ri], held[ri]))
            print(f"  {v} rule {ri + 1}/{len(rules_run)} done ({time.time() - t0:.0f} s)", file=sys.stderr, flush=True)
        res["variants"][v] = {"verdict": verdict(rr), "rules": rr}
    res["seconds"] = round(time.time() - t0, 1)
    res["activity_only_check"] = activity_only
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_measure_seed{seed}{'_activity_only' if activity_only else ''}.json").write_text(json.dumps(res, indent=1, default=list), encoding="utf-8")
    return res


def selftest() -> None:
    rng = random.Random(3)
    gold = {("a", "b"), ("b", "c"), ("c", "a"), ("a", "c"), ("d", "a")}
    from collections import Counter
    for _ in range(50):
        s = shuffle_targets(gold, rng)
        assert Counter(a for a, _b in s) == Counter(a for a, _b in gold)
        assert Counter(b for _a, b in s) == Counter(b for _a, b in gold)
        assert all(a != b for a, b in s) and len(s) == len(gold)
    r = draw_rules(5)
    assert len({(x["target"], x["r1"], x["d1"], x["r2"], x["d2"]) for x in r}) == N_RULES
    w0, w1 = make_world(r[0], 123, False), make_world(r[0], 123, True)
    assert set(w0["facts"]) <= set(w1["facts"]) and w0["target"] == w1["target"], "variants must be paired"
    assert content_sha(5)[0] == content_sha(5)[0]
    people = ["a", "b", "c"]
    top = degree_top(people, [("v", "a", "b"), ("v", "a", "c"), ("w", "c", "b")], (("v", "out"), ("w", "in")), 1, random.Random(1))
    assert top == {("a", "b")}, top
    print("ALL OK (selftest)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--expect-sha")
    ap.add_argument("--rules", type=int, help="development only: first N rules")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--activity-only", action="store_true", help="bench check on development seeds: the criterion must fail")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    s = a.seed
    if s in RESERVED:
        sys.exit(f"seed {s} is reserved for another use")
    if s in USED_SEEDS and s not in DEBUG_SEEDS:
        sys.exit(f"seed {s} was already used by a measurement")
    if a.dry_run:
        t = time.time()
        sha, rules, counts = content_sha(s)
        dt = time.time() - t
        print(f"seed {s}: {len(rules)} distinct hidden rules (not shown), {N_DEV} dev + {N_HELD} held-out worlds per rule, "
              f"{len(rules) * N_HELD} held-out worlds per variant, variants {VARIANTS}")
        for v, c in counts.items():
            print(f"  {v}: {c['facts']} facts (target links included), {c['target_links']} target links")
        print(f"content sha {sha}  (generation {dt:.1f} s); estimated run ~{EST_S_PER_RULE_VARIANT * 2 * len(rules) / 60:.0f} min, 0 API call")
        return
    if a.activity_only and s not in DEBUG_SEEDS:
        sys.exit("--activity-only is a bench check on the development seeds only")
    if s not in DEBUG_SEEDS:
        sha = content_sha(s)[0]
        if a.expect_sha != sha:
            sys.exit(f"measurement seed: --expect-sha must be the dry run's sha (got {a.expect_sha}, content {sha})")
        if a.rules:
            sys.exit("--rules is for development only")
    r = run(s, a.rules, a.activity_only)
    for v, x in r["variants"].items():
        vd = x["verdict"]
        print(f"{v}: worlds {vd['worlds']}, rules {vd['rules']}, planted found {vd['S1_planted_found']}")
        print(f"  mean F1 {vd['mean_f1']}")
        for k in ("S2_vs_target_shuffle", "S3_vs_D", "S4_vs_K1"):
            c = vd[k]
            print(f"  {k}: mean gain {c['mean_gain']}, rules {c['rules_won']}-{c['rules_lost']}-{c['rules_tied']} p {c['p']:.3g}, "
                  f"worlds {c['worlds_won']}-{c['worlds_lost']}, min rule gain {min(c['rule_gains']):.3f}")
        print(f"  S5 counts (rules with gain >= G): {vd['S5_counts']}")
        print(f"  learn on shuffled dev: {vd['learn_on_shuffled']}; historical bar F1<=0.15 on K2a/K2b: {vd['historical_bar_0.15']}")
        print(f"  S6 strict: {vd['S6_strict']}")
        print("  " + "  ".join(f"{k} {'PASS' if vd[k] else 'FAIL'}" for k in ("S1", "S2", "S3", "S4", "S5", "S6"))
              + f"  -> {'ESTABLISHED' if vd['ESTABLISHED'] else 'NOT ESTABLISHED'}")
    print(f"content sha {r['content_sha']}  {r['seconds']} s")


EST_S_PER_RULE_VARIANT = 5.0       # measured on the development seeds (logbook 202), used by the dry run only

if __name__ == "__main__":
    main()


def reverdict(path: str) -> dict:
    """Recompute the verdict from an archived result (development check of logbook 203)."""
    r = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return {v: verdict(x["rules"]) for v, x in r["variants"].items()}
