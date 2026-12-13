#!/usr/bin/env python
"""
Two questions to separate two compatible bearers (logbook 219, sandbox). Offline, 0 API call, development seeds 5 and 11
only. Same situations, weights, update, threshold, candidates (world 0), evaluation set (worlds 1-9) and gain model as
n°217. Common first question q1 = n°218's E. Strategies: Z, S1 (q1), F2 (q1 + q2 chosen before any answer, expected
gain averaged over a1), D2 (q1 + q2 chosen after a1), RR (exact mean over unordered pairs of distinct candidates).

  python -W ignore tools/path_question_two.py --seed 5 11
"""
from __future__ import annotations

import argparse
import itertools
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
import path_question_ev as EV                                                                   # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"
TIE = EV.TIE


def eu(q, w, ctx):
    return EV.expected_utility(ctx["dec0"][q], w, ctx["cands"], ctx["thr"], ctx["eval_decs"])["EU"]


def best_set(scores: dict) -> list:
    m = max(scores.values())
    return sorted(q for q, s in scores.items() if s >= m - TIE)


def answer(q, ctx):
    return "yes" if q in ctx["gold0"] else "no"


def after(w, q, a, ctx):
    return Q.update(w, ctx["cands"], EV.admits(ctx["dec0"][q]), a)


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
        after_ = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        n = len(probe)
        j9["checked"] += len(before)
        j9["bad"] += sum(x != "unknown" for x in before[:n] + after_[:n]) + sum(x != "yes" for x in before[n:] + after_[n:])
        gn.shutdown()
        worlds.append({"dec": dec, "gold": set(w["target"])})
    ctx = {"cands": cands, "thr": thr, "dec0": worlds[0]["dec"], "gold0": worlds[0]["gold"],
           "eval_decs": [d for w in worlds[1:] for p, d in sorted(w["dec"].items()) if d["bearer"] == "ambiguous"]}
    eval_items = [(d, p in w["gold"]) for w in worlds[1:] for p, d in sorted(w["dec"].items()) if d["bearer"] == "ambiguous"]
    start = {c["label"]: 0.5 for c in cands}
    cq = sorted(p for p, d in worlds[0]["dec"].items() if d["bearer"] == "ambiguous")
    # common first question (n°218's E)
    q1 = best_set({q: eu(q, start, ctx) for q in cq})[0]
    rest = [q for q in cq if q != q1]
    py1 = EV.p_yes_mix(start, cands, EV.admits(ctx["dec0"][q1]))
    w_after = {a: after(start, q1, a, ctx) for a in ("yes", "no")}
    eu2 = {a: {q: eu(q, w_after[a], ctx) for q in rest} for a in ("yes", "no")}
    best_yes, best_no = best_set(eu2["yes"]), best_set(eu2["no"])
    can_change = not set(best_yes) & set(best_no)
    fixed_scores = {q: py1 * eu2["yes"][q] + (1 - py1) * eu2["no"][q] for q in rest}
    q2f = best_set(fixed_scores)[0]
    a1 = answer(q1, ctx)
    w1 = w_after[a1]
    q2d = best_set(eu2[a1])[0]

    def fav(w):
        return "tie" if abs(w[truth] - 0.5) < 1e-12 else "true" if w[truth] > 0.5 else "other"

    def two(q2, w_first=w1, forced=None):
        a2 = forced or answer(q2, ctx)
        w2 = after(w_first, q2, a2, ctx) if a2 != "unknown" else dict(w_first)
        return {"q2": q2, "a2": a2, "weights": w2, "score": EV.score(eval_items, w2, thr)}

    def orient(w_a, w_b):
        if w_a[truth] < 0.5:
            if w_b[truth] > 0.5:
                return "corrected"
            return "aggravated" if w_b[truth] < w_a[truth] - 1e-12 else "still misleading, lighter"
        if w_a[truth] > 0.5 and w_b[truth] < 0.5:
            return "good turned misleading"
        return "good kept" if w_a[truth] > 0.5 else "tie"

    S1 = EV.score(eval_items, w1, thr)
    F2, D2 = two(q2f), two(q2d)
    unk = two(q2f, forced="unknown")
    rr = {"right": 0.0, "wrong": 0.0, "abstain": 0.0, "net": 0.0}
    rr_orient = {}
    pairs = list(itertools.combinations(cq, 2))
    for qa, qb in pairs:
        wa = after(start, qa, answer(qa, ctx), ctx)
        wb = after(wa, qb, answer(qb, ctx), ctx)
        s = EV.score(eval_items, wb, thr)
        for f in rr:
            rr[f] += s[f] / len(pairs)
        o = orient(wa, wb)
        rr_orient[o] = rr_orient.get(o, 0) + 1 / len(pairs)
    return {"situation": si, "type": sit["type"], "rule": PB.describe_rule(rule), "true_bearer": truth, "threshold": round(thr, 4),
            "candidates": len(cq), "q1": q1, "a1": a1, "w1": w1, "first_orientation": fav(w1),
            "best_q2_if_yes": best_yes, "best_q2_if_no": best_no, "can_change": can_change,
            "Z": EV.score(eval_items, start, thr), "S1": S1,
            "F2": dict(F2, orientation=orient(w1, F2["weights"])), "D2": dict(D2, orientation=orient(w1, D2["weights"])),
            "RR": rr, "RR_orientation": {k: round(v, 3) for k, v in rr_orient.items()},
            "unknown_equals_S1": unk["score"] == S1, "j9": j9}


def verdict(res: list) -> dict:
    def net(s, k):
        x = s[k]["score"] if k in ("F2", "D2") else s[k]
        return x["net"]

    def pooled(k):
        return {f: round(sum((s[k]["score"] if k in ("F2", "D2") else s[k])[f] for s in res), 2) for f in ("right", "wrong", "abstain", "net")}

    def wtl(a, b):
        w = sum(net(s, a) > net(s, b) + 1e-9 for s in res)
        l = sum(net(s, a) < net(s, b) - 1e-9 for s in res)
        return {"won": w, "tied": len(res) - w - l, "lost": l, "p": round(Q.sign(w, l), 4)}
    v = {"pooled": {k: pooled(k) for k in ("Z", "S1", "F2", "D2", "RR")}}
    v["C0"] = {"choice_can_change": sum(s["can_change"] for s in res), "of": len(res),
               "D2_differs_from_F2": sum(s["F2"]["q2"] != s["D2"]["q2"] for s in res)}
    v["W1"] = dict(wtl("F2", "S1"), gain=round(v["pooled"]["F2"]["net"] - v["pooled"]["S1"]["net"], 2))
    v["W1"]["pass"] = v["pooled"]["F2"]["net"] > v["pooled"]["S1"]["net"] and v["W1"]["won"] > v["W1"]["lost"]
    v["W2"] = dict(wtl("D2", "F2"), gain=round(v["pooled"]["D2"]["net"] - v["pooled"]["F2"]["net"], 2))
    v["W2"]["pass"] = v["pooled"]["D2"]["net"] > v["pooled"]["F2"]["net"] and v["W2"]["won"] > v["W2"]["lost"]
    v["W3"] = {"F2_vs_RR": wtl("F2", "RR"), "D2_vs_RR": wtl("D2", "RR")}
    v["W4"] = {"unknown_equals_S1": sum(s["unknown_equals_S1"] for s in res), "of": len(res)}
    v["W4"]["pass"] = v["W4"]["unknown_equals_S1"] == len(res)
    v["W5"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    v["W5"]["pass"] = v["W5"]["bad"] == 0
    v["orientation"] = {k: {} for k in ("F2", "D2")}
    for k in ("F2", "D2"):
        for s in res:
            o = s[k]["orientation"]
            v["orientation"][k][o] = v["orientation"][k].get(o, 0) + 1
    rr = {}
    for s in res:
        for o, x in s["RR_orientation"].items():
            rr[o] = round(rr.get(o, 0) + x, 2)
    v["orientation"]["RR_expected_situations"] = rr
    v["first_orientation"] = {o: sum(s["first_orientation"] == o for s in res) for o in ("true", "other", "tie")}
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, nargs="+", required=True)
    a = ap.parse_args()
    if any(s not in DEBUG_SEEDS for s in a.seed):
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only (67 reserved, 89 in reserve)")
    t0 = time.time()
    res = []
    for seed in a.seed:
        for si, sit in enumerate(C.situations(seed)):
            if sit["type"].startswith("conf"):
                r = run_situation(seed, si, sit)
                r["seed"] = seed
                res.append(r)
                print(f"  seed {seed} situation {si} {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    f = lambda x: f"{x['right']:.0f}/{x['wrong']:.0f}/{x['abstain']:.0f} ({x['net']:+.1f})"   # noqa: E731
    for s in res:
        print(f"seed {s['seed']} s{s['situation']} ({s['type']}, thr {s['threshold']}): a1 {s['a1']} -> {s['first_orientation']}; "
              f"can change {s['can_change']} | S1 {f(s['S1'])}  F2 {f(s['F2']['score'])} [{s['F2']['a2']}, {s['F2']['orientation']}]  "
              f"D2 {f(s['D2']['score'])} [{s['D2']['a2']}, {s['D2']['orientation']}]  RR {f(s['RR'])}")
    v = verdict(res)
    print("pooled", v["pooled"])
    for k in ("C0", "W1", "W2", "W3", "W4", "W5", "orientation", "first_orientation"):
        print(f"{k} {('PASS' if v[k]['pass'] else 'FAIL') if isinstance(v[k], dict) and 'pass' in v[k] else ''}  {v[k]}")
    print(f"{time.time() - t0:.0f} s")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "path_question_two_seeds5_11.json").write_text(json.dumps({"verdict": v, "situations": res}, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
