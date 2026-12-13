#!/usr/bin/env python
"""
Choosing the one question by expected net gain (logbook 217, sandbox). Offline, 0 API call, development seeds 5 and 11
only. The 16 confounded situations of n°213-216; n°215's weights, update and 0.6 expected-precision rule. Candidates =
diverging pairs of held-out world 0; evaluation = diverging pairs of held-out worlds 1-9. Strategies: Z zero question,
A first alphabetical, R exact uniform mean over all candidates, E argmax expected utility (ties: first sorted).

  python -W ignore tools/path_question_ev.py --seed 5 11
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

from living_bench import DEBUG_SEEDS                                                            # noqa: E402
import path_mining as B                                                                         # noqa: E402
import path_bearer as PB                                                                        # noqa: E402
import path_confound as C                                                                       # noqa: E402
import path_question as Q                                                                       # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"
TIE = 1e-9


def admits(d: dict) -> dict:
    return {l: x["conjecture"] for l, x in d["per_bearer"].items()}


def p_yes_mix(weights: dict, cands: list, adm: dict) -> float:
    return sum(weights[c["label"]] * Q.p_yes(c, adm[c["label"]]) for c in cands)


def expected_utility(qd: dict, weights: dict, cands: list, thr: float, eval_decs: list) -> dict:
    """EU of asking the pair whose decision is qd: no masked target is read (only rates, weights, visible structure)."""
    adm_q = admits(qd)
    py = p_yes_mix(weights, cands, adm_q)
    out = {"p_yes": py}
    for a in ("yes", "no"):
        w2 = Q.update(weights, cands, adm_q, a)
        u = 0.0
        for d in eval_decs:
            if Q.decide(d, w2, thr):
                u += 2 * p_yes_mix(w2, cands, admits(d)) - 1
        out[f"U_{a}"] = u
    out["EU"] = py * out["U_yes"] + (1 - py) * out["U_no"]
    return out


def score(eval_items: list, weights: dict, thr: float) -> dict:
    s = {"right": 0, "wrong": 0, "abstain": 0}
    for d, gold in eval_items:
        s[("right" if gold else "wrong") if Q.decide(d, weights, thr) else "abstain"] += 1
    s["net"] = s["right"] - s["wrong"]
    return s


def run_situation(seed: int, si: int, sit: dict) -> dict:
    tgt = sit["target"]
    dev = [C.make_world(sit, seed * 100000 + si * 1000 + w + 5500, True) for w in range(C.N_DEV)]
    held = [C.make_world(sit, seed * 100000 + si * 1000 + w + 5700, False) for w in range(C.N_HELD)]
    mem, attrs_list = [], []
    for w in dev:
        gn = PB.tell(w, tgt, mask=False)
        facts = B.told_facts(gn, w["people"])
        mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
        attrs_list.append(PB.told_attrs(gn, w["people"]))
        gn.shutdown()
    rule = PM.bearer_learn(mem, attrs_list, tgt)
    cands = PM.bearer_candidates(rule)
    for c in cands:
        c["label"] = PM._label(c)
    thr = Q.threshold(cands)
    truth = PM._label({"role": "x" if sit["type"] == "conf_source" else "y", "attr": sit["attr"], "admitted": sit["value"]})
    worlds, j9 = [], {"checked": 0, "bad": 0}
    for wi, w in enumerate(held):
        gn = PB.tell(w, tgt, mask=True)
        facts = B.told_facts(gn, w["people"])
        at = PB.told_attrs(gn, w["people"])
        dec = PM.bearer_decide_all(PM.LinkIndex(facts), at, rule, cands)
        probe = sorted(set(w["target"]) | {p for p, d in dec.items() if d["conjecture"]})
        sample = random.Random(seed * 100000 + si * 1000 + wi + 5950).sample(sorted(facts), 30)
        before = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        after = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        n = len(probe)
        j9["checked"] += len(before)
        j9["bad"] += sum(x != "unknown" for x in before[:n] + after[:n]) + sum(x != "yes" for x in before[n:] + after[n:])
        gn.shutdown()
        worlds.append({"dec": dec, "gold": set(w["target"])})
    start = {c["label"]: 0.5 for c in cands}
    cand_pairs = sorted(p for p, d in worlds[0]["dec"].items() if d["bearer"] == "ambiguous")
    eval_decs = [d for w in worlds[1:] for p, d in sorted(w["dec"].items()) if d["bearer"] == "ambiguous"]
    eval_items = [(d, p in w["gold"]) for w in worlds[1:] for p, d in sorted(w["dec"].items()) if d["bearer"] == "ambiguous"]
    agree = {"right": 0, "wrong": 0, "abstain": 0}
    for w in worlds[1:]:
        for p, d in w["dec"].items():
            if d["bearer"] != "ambiguous":
                agree[("right" if p in w["gold"] else "wrong") if d["conjecture"] else "abstain"] += 1
    # utilities first (no masked link read)
    eu = {q: expected_utility(worlds[0]["dec"][q], start, cands, thr, eval_decs) for q in cand_pairs}
    vals = sorted({round(x["EU"], 9) for x in eu.values()})
    best = max(x["EU"] for x in eu.values())
    e_q = next(q for q in cand_pairs if eu[q]["EU"] >= best - TIE)
    all_tied = max(x["EU"] for x in eu.values()) - min(x["EU"] for x in eu.values()) < TIE
    # replays (the oracle reads world 0's hidden target of the asked pair)
    def replay(q, forced=None):
        d = worlds[0]["dec"][q]
        ans = forced or ("yes" if q in worlds[0]["gold"] else "no")
        w2 = Q.update(start, cands, admits(d), ans)
        fav = "tie" if abs(w2[truth] - 0.5) < 1e-12 else "true bearer" if w2[truth] > 0.5 else "other bearer"
        return {"question": q, "answer": ans, "weights": w2, "favours": fav, "score": score(eval_items, w2, thr)}
    per_cand = {q: replay(q) for q in cand_pairs}
    R = {f: sum(per_cand[q]["score"][f] for q in cand_pairs) / len(cand_pairs) for f in ("right", "wrong", "abstain", "net")}
    R["favours"] = {f: sum(per_cand[q]["favours"] == f for q in cand_pairs) for f in ("true bearer", "other bearer", "tie")}
    E, A = per_cand[e_q], per_cand[cand_pairs[0]]
    unk = replay(e_q, forced="unknown")
    Z = score(eval_items, start, thr)
    return {"situation": si, "type": sit["type"], "rule": PB.describe_rule(rule), "true_bearer": truth, "threshold": round(thr, 4),
            "candidates": len(cand_pairs), "distinct_utilities": len(vals), "all_tied": all_tied,
            "utilities": {f"{a},{b}": {k: round(v, 4) for k, v in x.items()} for (a, b), x in eu.items()},
            "E": dict(E, EU=round(eu[e_q]["EU"], 4)), "A": dict(A, EU=round(eu[cand_pairs[0]]["EU"], 4)), "R": R, "Z": Z,
            "unknown_equals_zero": unk["score"] == Z and unk["weights"] == start, "agreeing": agree, "j9": j9}


def verdict(res: list) -> dict:
    v = {"V0": {"situations_with_distinct_utilities": sum(not s["all_tied"] for s in res), "of": len(res)}}
    v["V0"]["pass"] = v["V0"]["situations_with_distinct_utilities"] > 0
    pooled = {k: {f: sum((s[k]["score"] if k in ("E", "A") else s[k])[f] for s in res) for f in ("right", "wrong", "abstain", "net")}
              for k in ("Z", "A", "E", "R")}
    v["pooled"] = pooled

    def wtl(xs, ys):
        w = sum(x > y + 1e-9 for x, y in zip(xs, ys))
        l = sum(x < y - 1e-9 for x, y in zip(xs, ys))
        return {"won": w, "tied": len(xs) - w - l, "lost": l, "p": round(Q.sign(w, l), 4)}
    En = [s["E"]["score"]["net"] for s in res]
    v["V1"] = dict(wtl(En, [s["R"]["net"] for s in res]), net_E=pooled["E"]["net"], net_R_mean=round(pooled["R"]["net"], 2))
    v["V1"]["pass"] = pooled["E"]["net"] > pooled["R"]["net"] and v["V1"]["won"] > v["V1"]["lost"]
    v["V2"] = {"vs_A": dict(wtl(En, [s["A"]["score"]["net"] for s in res]), net_A=pooled["A"]["net"]),
               "vs_Z": dict(wtl(En, [s["Z"]["net"] for s in res]), net_Z=pooled["Z"]["net"])}
    v["V2"]["pass"] = pooled["E"]["net"] >= pooled["A"]["net"] and pooled["E"]["net"] > pooled["Z"]["net"]
    v["V3"] = {"sum_expected": round(sum(s["E"]["EU"] for s in res), 1), "realised": pooled["E"]["net"]}
    v["V4"] = {"unknown_equals_zero": sum(s["unknown_equals_zero"] for s in res), "of": len(res)}
    v["V4"]["pass"] = v["V4"]["unknown_equals_zero"] == len(res)
    v["V5"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    v["V5"]["pass"] = v["V5"]["bad"] == 0
    v["favours"] = {"E": {f: sum(s["E"]["favours"] == f for s in res) for f in ("true bearer", "other bearer", "tie")},
                    "A": {f: sum(s["A"]["favours"] == f for s in res) for f in ("true bearer", "other bearer", "tie")}}
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, nargs="+", required=True)
    a = ap.parse_args()
    if any(s not in DEBUG_SEEDS for s in a.seed):
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only (67 reserved, 89 intact)")
    t0 = time.time()
    res = []
    for seed in a.seed:
        for si, sit in enumerate(C.situations(seed)):
            if sit["type"].startswith("conf"):
                r = run_situation(seed, si, sit)
                r["seed"] = seed
                res.append(r)
                print(f"  seed {seed} situation {si} {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    tied = [(s["seed"], s["situation"]) for s in res if s["all_tied"]]
    print(f"V0 situations with distinct utilities {len(res) - len(tied)}/{len(res)}; all-tied situations: {tied}")
    if not tied or len(tied) < len(res):
        for s in res:
            f = lambda x: f"{x['right']}/{x['wrong']}/{x['abstain']} ({x['net']:+.1f})"   # noqa: E731
            print(f"seed {s['seed']} s{s['situation']} ({s['type']}, thr {s['threshold']}, {s['candidates']} cand, {s['distinct_utilities']} EU values): "
                  f"Z {f(s['Z'])}  A {f(s['A']['score'])}  E {f(s['E']['score'])}  R {f(s['R'])}  | E EU {s['E']['EU']:+.1f}, {s['E']['answer']} -> {s['E']['favours']}")
    v = verdict(res)
    for k in ("V0", "V1", "V2", "V3", "V4", "V5"):
        print(f"{k} {('PASS' if v[k]['pass'] else 'FAIL') if 'pass' in v[k] else ''}  {v[k]}")
    print("pooled", {k: {f: round(x, 1) for f, x in d.items()} for k, d in v["pooled"].items()}, "favours", v["favours"], f"{time.time() - t0:.0f} s")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "path_question_ev_seeds5_11.json").write_text(json.dumps({"verdict": v, "situations": res}, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
