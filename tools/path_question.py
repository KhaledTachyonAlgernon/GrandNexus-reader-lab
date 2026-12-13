#!/usr/bin/env python
"""
One question to separate two compatible bearers (logbook 215, sandbox). Offline, 0 API call, development seeds 5 and 11
only. The 8 confounded situations of n°213-214 per seed; strategies Z (zero question), G (GrandNexus: first diverging
pair of held-out world 0), R (random diverging pair of world 0); Bayes weights from 0.5 / 0.5, likelihoods from the dev
pure rates; conjecture on a diverging pair iff W r_adm + (1 - W) r_exc >= 0.6 and W > 0.5. Criteria Q1-Q5 in logbook 215.

  python -W ignore tools/path_question.py --seed 5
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

from living_bench import DEBUG_SEEDS                                                            # noqa: E402
import path_mining as B                                                                         # noqa: E402
import path_bearer as PB                                                                        # noqa: E402
import path_confound as C                                                                       # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"
BAR = 0.6


def sign(w: int, l: int) -> float:
    n = w + l
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2 ** n)


def p_yes(c: dict, admits: bool) -> float:
    return c["rate_admitted"] if admits else c["rate_excluded"]


def update(weights: dict, cands: list, admits: dict, answer: str) -> dict:
    """Bayes on the bearers' weights; 'unknown' leaves them unchanged."""
    if answer == "unknown":
        return dict(weights)
    lik = {c["label"]: (p_yes(c, admits[c["label"]]) if answer == "yes" else 1 - p_yes(c, admits[c["label"]])) for c in cands}
    s = sum(weights[l] * lik[l] for l in weights)
    return {l: weights[l] * lik[l] / s for l in weights}


def threshold(cands: list) -> float:
    """Smallest admitting weight with expected precision >= BAR (dev rates; bearers share them here, the max is taken)."""
    return max((BAR - c["rate_excluded"]) / (c["rate_admitted"] - c["rate_excluded"]) for c in cands)


def decide(d: dict, weights: dict, thr: float) -> bool:
    """A diverging pair: conjecture iff the admitting bearers' weight passes the threshold and exceeds 0.5."""
    W = sum(weights[l] for l, x in d["per_bearer"].items() if x["conjecture"])
    return W > 0.5 and W >= thr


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
    thr = threshold(cands)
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
    div0 = sorted(p for p, d in worlds[0]["dec"].items() if d["bearer"] == "ambiguous")
    asked = {"G": div0[0], "R": random.Random(seed * 7919 * 1000 + 215 * 100 + si).choice(div0)}
    start = {c["label"]: 0.5 for c in cands}
    strat = {"Z": {"question": None, "weights": dict(start)}}
    for name in ("G", "R", "G_unknown"):
        q = asked["R" if name == "R" else "G"]
        d = worlds[0]["dec"][q]
        admits = {l: x["conjecture"] for l, x in d["per_bearer"].items()}
        probs = {c["label"]: {"yes": round(p_yes(c, admits[c["label"]]), 4), "no": round(1 - p_yes(c, admits[c["label"]]), 4)} for c in cands}
        answer = "unknown" if name == "G_unknown" else ("yes" if q in worlds[0]["gold"] else "no")
        wts = update(start, cands, admits, answer)
        fav = ("tie" if abs(wts[truth] - 0.5) < 1e-12 else "true bearer" if wts[truth] > 0.5 else "other bearer")
        strat[name] = {"question": q, "probabilities_before": probs, "answer": answer, "weights": wts, "favours": fav,
                       "budget_used": 1, "passes_threshold": max(wts.values()) >= thr and max(wts.values()) > 0.5}
    excluded = {asked["G"], asked["R"]}
    score = {k: {"right": 0, "wrong": 0, "abstain": 0} for k in strat}
    agree = {"right": 0, "wrong": 0, "abstain": 0}
    same_unknown = True
    for wi, w in enumerate(worlds):
        for p, d in w["dec"].items():
            if d["bearer"] != "ambiguous":
                key = ("right" if p in w["gold"] else "wrong") if d["conjecture"] else "abstain"
                agree[key] += 1
                continue
            if wi == 0 and p in excluded:
                continue
            for k, s in strat.items():
                conj = decide(d, s["weights"], thr)
                score[k][("right" if p in w["gold"] else "wrong") if conj else "abstain"] += 1
            if decide(d, strat["G_unknown"]["weights"], thr) != decide(d, strat["Z"]["weights"], thr):
                same_unknown = False
    return {"situation": si, "type": sit["type"], "rule": PB.describe_rule(rule), "true_bearer": truth, "threshold": round(thr, 4),
            "rates": {c["label"]: [round(c["rate_admitted"], 4), round(c["rate_excluded"], 4)] for c in cands},
            "strategies": strat, "score": score, "agreeing": agree, "unknown_equals_zero": same_unknown, "j9": j9}


def net(s, k):
    return s["score"][k]["right"] - s["score"][k]["wrong"]


def verdict(res: list) -> dict:
    v = {"pooled": {k: {f: sum(s["score"][k][f] for s in res) for f in ("right", "wrong", "abstain")} for k in ("Z", "G", "R", "G_unknown")}}
    for k in v["pooled"]:
        v["pooled"][k]["net"] = v["pooled"][k]["right"] - v["pooled"][k]["wrong"]
    def wtl(a, b):
        w = sum(net(s, a) > net(s, b) for s in res)
        l = sum(net(s, a) < net(s, b) for s in res)
        return {"won": w, "tied": len(res) - w - l, "lost": l, "p": round(sign(w, l), 4)}
    v["Q1"] = dict(wtl("G", "Z"), net_G=v["pooled"]["G"]["net"], net_Z=v["pooled"]["Z"]["net"])
    v["Q1"]["pass"] = v["Q1"]["net_G"] > v["Q1"]["net_Z"] and v["Q1"]["won"] > v["Q1"]["lost"]
    v["Q2"] = dict(wtl("G", "R"), net_G=v["pooled"]["G"]["net"], net_R=v["pooled"]["R"]["net"],
                   same_question=sum(s["strategies"]["G"]["question"] == s["strategies"]["R"]["question"] for s in res))
    v["Q2"]["pass"] = v["Q2"]["net_G"] >= v["Q2"]["net_R"]
    v["Q3"] = {k: {f: sum(s["strategies"][k]["favours"] == f for s in res) for f in ("true bearer", "other bearer", "tie")} for k in ("G", "R")}
    v["Q3"]["passes_threshold"] = {k: sum(s["strategies"][k]["passes_threshold"] for s in res) for k in ("G", "R")}
    v["Q4"] = {"unknown_equals_zero": sum(s["unknown_equals_zero"] for s in res), "of": len(res)}
    v["Q4"]["pass"] = v["Q4"]["unknown_equals_zero"] == len(res)
    v["Q5"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    v["Q5"]["pass"] = v["Q5"]["bad"] == 0
    return v


def run(seed: int) -> dict:
    t0 = time.time()
    res = []
    for si, sit in enumerate(C.situations(seed)):
        if sit["type"].startswith("conf"):
            res.append(run_situation(seed, si, sit))
            print(f"  situation {si + 1} ({sit['type']}) {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    out = {"seed": seed, "verdict": verdict(res), "situations": res, "seconds": round(time.time() - t0, 1)}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_question_seed{seed}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, nargs="+", required=True)
    a = ap.parse_args()
    if any(s not in DEBUG_SEEDS for s in a.seed):
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only (67 reserved, 89 free)")
    allres = []
    for seed in a.seed:
        r = run(seed)
        allres += r["situations"]
        for s in r["situations"]:
            g, rr = s["strategies"]["G"], s["strategies"]["R"]
            print(f"seed {seed} sit {s['situation']} ({s['type']}, thr {s['threshold']}): "
                  + "  ".join(f"{k} {s['score'][k]['right']}/{s['score'][k]['wrong']}/{s['score'][k]['abstain']}" for k in ("Z", "G", "R"))
                  + f"  | G {g['answer']} -> {g['favours']}  R {rr['answer']} -> {rr['favours']}")
    v = verdict(allres)
    print("pooled (right/wrong/abstain/net):", {k: tuple(x.values()) for k, x in v["pooled"].items()})
    for k in ("Q1", "Q2", "Q3", "Q4", "Q5"):
        print(f"{k} {('PASS' if v[k]['pass'] else 'FAIL') if 'pass' in v[k] else ''}  {v[k]}")
    if len(a.seed) > 1:
        (RESULTS_DIR / "path_question_pooled.json").write_text(json.dumps(v, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
