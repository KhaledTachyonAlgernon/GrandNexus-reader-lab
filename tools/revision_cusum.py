#!/usr/bin/env python
"""
Development comparison (logbook 229-230, sandbox): GrandNexus's hypothesis revision vs a per-role CUSUM vs a window of
the last w observations, on n°189's multi-role worlds (--noisy-change), exception rate 10% and 25%. Offline, structured
facts, 0 API call, development seeds 5 and 11 only (seeds 67 and 89 refused).

Each mechanism gets, per role, the same observations in the same order and predicts 'calm?' for the new person before
its value is revealed. G = induction.induce_revising (the engine's function, T = 0.3, k = min_cases); W = majority of
the last w observations; C = CUSUM on the log-likelihood ratio, noise e estimated only from observations already
received (pooled over the world's roles); current = induce over all cases (information).

    python -W ignore tools/revision_cusum.py                  # curves, budgets, Dot's paired case, settings (JSON)
    python -W ignore tools/revision_cusum.py --consistency    # K0: G k=3 / W w=3 = the living-memory bench (slow)
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import statistics
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import revision_multirole as RM                                                                # noqa: E402
from grandnexus.memory.induction import induce, induce_revising                                 # noqa: E402
from living_open import sign_test                                                              # noqa: E402

SEEDS, REFUSED = (5, 11), (67, 89)
P_LEVELS = (0.10, 0.25)
WORLDS = 40
T = 0.3
G_K = (2, 3, 4, 5)
W_W = (3, 5, 7, 9)
C_H = tuple(x / 2 for x in range(3, 17))           # 1.5 .. 8.0
BUDGETS = (0.1, 0.25, 0.5, 1.0)
BURSTS = (2, 3, 4)
OUT = ROOT / "tests_lab" / "resultats" / "living" / "revision_cusum_dev.json"
Q = RM.QUALITY


def yn(b):
    return None if b is None else ("yes" if b else "no")


# ---- mechanisms: each is a factory -> object with predict(step) and observe(step)
class G:
    def __init__(self, k):
        self.k, self.seq = k, {}

    def predict(self, st):
        seq = self.seq.get(st["ri"], [])
        if not seq:
            return None
        hs = induce_revising({p: {st["role"]} for p, _v in seq}, [(p, Q, v) for p, v in seq], T, min_cases=self.k)
        return yn(hs[0]["polarity"]) if hs else None

    def observe(self, st):
        self.seq.setdefault(st["ri"], []).append((st["name"].lower(), st["value"]))


class Current(G):
    def __init__(self):
        super().__init__(3)

    def predict(self, st):
        seq = self.seq.get(st["ri"], [])
        hs = induce({p: ({st["role"]}, {Q: v}) for p, v in seq}, T)
        return yn(hs[0]["polarity"]) if hs else None


class W:
    def __init__(self, w):
        self.w, self.h = w, {}

    def predict(self, st):
        h = self.h.get(st["ri"], [])
        return yn(sum(h[-self.w:]) * 2 > self.w) if len(h) >= self.w else None

    def observe(self, st):
        self.h.setdefault(st["ri"], []).append(st["value"])


class C:
    """CUSUM per role. e from observations already received (pooled), unless future_e (mutant M_look of n°229)."""

    def __init__(self, h, future_e=None):
        self.hth, self.h, self.held, self.S = h, {}, {}, {}
        self.judged, self.contra, self.future_e = 0, 0, future_e

    def e(self):
        if self.future_e is not None:
            return self.future_e
        return min(0.45, max(0.02, (self.contra + 1) / (self.judged + 5)))

    def predict(self, st):
        return yn(self.held.get(st["ri"]))

    def observe(self, st):
        r, v = st["ri"], st["value"]
        hist = self.h.setdefault(r, [])
        hist.append(v)
        if r not in self.held:
            if len(hist) == 3:
                self.held[r], self.S[r] = sum(hist) >= 2, 0.0
            return
        e = self.e()
        contra = v != self.held[r]
        self.judged += 1
        self.contra += contra
        llr = math.log((1 - e) / e) if contra else math.log(e / (1 - e))
        self.S[r] = max(0.0, self.S[r] + llr)
        if self.S[r] >= self.hth:
            self.held[r], self.S[r] = not self.held[r], 0.0


def mechanisms():
    out = {f"G k={k}": (lambda k=k: G(k)) for k in G_K}
    out.update({f"W w={w}": (lambda w=w: W(w)) for w in W_W})
    out.update({f"C h={h:g}": (lambda h=h: C(h)) for h in C_H})
    out["current"] = Current
    return out


def family(label):
    return "current" if label == "current" else label.split()[0]


def run(wd, makers):
    ms = {k: f() for k, f in makers.items()}
    preds = []
    for st in wd["steps"]:
        preds.append({k: m.predict(st) for k, m in ms.items()})
        for m in ms.values():
            m.observe(st)
    return preds


def score(wd, preds, labels):
    RM.METHODS = tuple(labels)
    sc = RM.score(wd, preds)
    for lab in labels:
        s = sc[lab]
        s["delay_counted"] = s["delay"] if not s["censored"] else RM.PER_ROLE - wd["c"]
        s["net"] = s["right"] - s["wrong"]
    return sc


# ---- worlds
def worlds(seed, p, n=WORLDS):
    RM.P_EXC = p
    return [RM.world_of(seed, w, noisy_change=True) for w in range(n)]


def paired(seed, p, wd, L):
    """Dot's case: same observations up to and including a burst of L contradictions at c on the changing role; then A:
    the old rule resumes, B: the change persists (same noise draws)."""
    r2 = random.Random(seed * 1000 + wd["w"] + 777777)
    flip = [r2.random() < p for _ in range(RM.PER_ROLE)]
    pol, c = wd["pols"][wd["changing"]], wd["c"]

    def vals(resume):
        out = []
        for j in range(RM.PER_ROLE):
            if c <= j < c + L:
                out.append(not pol)                     # the burst, forced, identical in A and B
                continue
            base = pol if j < c or (resume and j >= c + L) else not pol
            out.append(base != flip[j])
        return out
    pair = {}
    for tag, resume in (("A", True), ("B", False)):
        v = vals(resume)
        steps = [dict(s, value=v[s["j"]]) if s["ri"] == wd["changing"] else dict(s) for s in wd["steps"]]
        pair[tag] = dict(wd, steps=steps)
    first_post = next(k for k, s in enumerate(wd["steps"]) if s["ri"] == wd["changing"] and s["j"] == c + L)
    burst_end = next(k for k, s in enumerate(wd["steps"]) if s["ri"] == wd["changing"] and s["j"] == c + L - 1)
    return pair, burst_end, first_post


def pair_report(pair, burst_end, first_post, makers):
    pa, pb = run(pair["A"], makers), run(pair["B"], makers)
    out = {}
    ch = pair["A"]["changing"]
    for lab in makers:
        same_before = all(pa[k][lab] == pb[k][lab] for k in range(first_post + 1))
        div = next((k for k in range(len(pa)) if pa[k][lab] != pb[k][lab]), None)
        expl = []
        if div is not None:
            expl = [(s["name"], s["value"], pair["B"]["steps"][k]["value"]) for k, s in enumerate(pair["A"]["steps"])
                    if burst_end < k < div and s["ri"] == ch]
        net = 0
        for tag, pr in (("A", pa), ("B", pb)):
            for k in range(burst_end + 1, len(pr)):
                a, g = pr[k][lab], yn(pair[tag]["steps"][k]["value"])
                net += 0 if a is None else (1 if a == g else -1)
        out[lab] = {"same_before": same_before, "diverge_step": div,
                    "diverge_after_obs": None if div is None else len(expl), "explained_by": expl, "net_after_burst": net}
    return out


def mutant_lookahead(seed, p, ws):
    """K2: a CUSUM whose e comes from the whole world (future included) must break D1 in at least one pair."""
    broken = 0
    for wd in ws:
        for L in BURSTS:
            pair, be, fp = paired(seed, p, wd, L)
            preds = {}
            for tag in ("A", "B"):
                vs = [s["value"] for s in pair[tag]["steps"]]
                e_all = min(0.45, max(0.02, sum(1 for s in pair[tag]["steps"]
                                                if s["value"] != pair[tag]["pols"][s["ri"]]) / len(vs)))
                preds[tag] = run(pair[tag], {"M": lambda e=e_all: C(4.0, future_e=e)})
            broken += any(preds["A"][k]["M"] != preds["B"][k]["M"] for k in range(fp + 1))
    return broken


def median(xs):
    return statistics.median(xs) if xs else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--consistency", action="store_true")
    ap.add_argument("--worlds", type=int, default=WORLDS)
    a = ap.parse_args()
    if any(s in REFUSED for s in SEEDS):
        raise SystemExit("refused seed")
    t0 = time.time()
    if a.consistency:
        bad = total = 0
        for seed in SEEDS:
            for p in P_LEVELS:
                for wd in worlds(seed, p, 20):
                    ref = RM.run_world(wd)["preds"]
                    mine = run(wd, {"G": lambda: G(3), "W": lambda: W(3)})
                    for r, m in zip(ref, mine):
                        total += 1
                        bad += (r["revising"] != m["G"]) + (r["window3"] != m["W"])
                print(f"K0 seed {seed} p {p}: mismatches so far {bad} / {total} steps", flush=True)
        print(f"K0 {'PASS' if bad == 0 else 'FAIL'}: {bad} mismatches on {total} steps ({time.time() - t0:.0f} s)")
        return 0 if bad == 0 else 1

    makers = mechanisms()
    labels = list(makers)
    report = {"logbook": "229-230", "worlds": a.worlds, "p_levels": P_LEVELS, "seeds": SEEDS, "runs": {}}
    k1_ok, k2 = True, {}
    for p in P_LEVELS:
        for seed in SEEDS:
            ws = worlds(seed, p, a.worlds)
            per_world = []
            for wd in ws:
                sc = score(wd, run(wd, makers), labels)
                per_world.append({"w": wd["w"], "c": wd["c"], "score": {lab: {k: sc[lab][k] for k in (
                    "right", "wrong", "abstain", "net", "useless", "useless_stable", "delay", "delay_counted", "censored")}
                    for lab in labels}})
            agg = {}
            for lab in labels:
                rows = [x["score"][lab] for x in per_world]
                agg[lab] = {"right": sum(r["right"] for r in rows), "wrong": sum(r["wrong"] for r in rows),
                            "abstain": sum(r["abstain"] for r in rows), "net": sum(r["net"] for r in rows),
                            "fa_per_world": round(sum(r["useless"] for r in rows) / len(rows), 3),
                            "delay_mean": round(sum(r["delay_counted"] for r in rows) / len(rows), 2),
                            "delay_median": median([r["delay_counted"] for r in rows]),
                            "missed": sum(r["censored"] for r in rows)}
            budgets = {}
            for B in BUDGETS:
                budgets[B] = {}
                for fam in ("G", "W", "C"):
                    ok = [lab for lab in labels if family(lab) == fam and agg[lab]["fa_per_world"] <= B]
                    best = min(ok, key=lambda lab: (agg[lab]["delay_mean"], agg[lab]["missed"])) if ok else None
                    budgets[B][fam] = None if best is None else {"setting": best, **{k: agg[best][k] for k in (
                        "fa_per_world", "delay_mean", "delay_median", "missed", "net")}}
            # Dot's paired case
            pairs = {}
            for L in BURSTS:
                reps = []
                for wd in ws:
                    pair, be, fp = paired(seed, p, wd, L)
                    reps.append(pair_report(pair, be, fp, makers))
                pairs[L] = {}
                for lab in labels:
                    rr = [r[lab] for r in reps]
                    same = sum(r["same_before"] for r in rr)
                    k1_ok &= same == len(rr)
                    divs = [r["diverge_after_obs"] for r in rr if r["diverge_after_obs"] is not None]
                    pairs[L][lab] = {"pairs": len(rr), "same_before": same, "diverged": len(divs),
                                     "diverge_after_obs_median": median(divs),
                                     "net_after_burst": sum(r["net_after_burst"] for r in rr),
                                     "example": next(({"w": ws[i]["w"], **rr[i]} for i in range(len(rr))
                                                      if rr[i]["diverge_step"] is not None), None)}
            k2[f"{seed}/{p}"] = mutant_lookahead(seed, p, ws)
            report["runs"][f"seed {seed} p {p}"] = {"sha": RM.content_sha(ws), "aggregate": agg, "budgets": budgets,
                                                    "paired": pairs, "per_world": per_world}
            print(f"seed {seed} p {p:.2f} sha {RM.content_sha(ws)} done ({time.time() - t0:.0f} s)", flush=True)
    # one setting per mechanism (n°229): highest net summed over both seeds and both p
    settings = {}
    for fam in ("G", "W", "C"):
        cand = [lab for lab in labels if family(lab) == fam]
        tot = {lab: sum(r["aggregate"][lab]["net"] for r in report["runs"].values()) for lab in cand}
        settings[fam] = {"setting": max(cand, key=lambda lab: tot[lab]), "net_total": tot}
    report["settings"] = settings
    # CUSUM better at a budget (n°229 rule): both seeds, delay lower by >= 1 with no more missed
    verdicts = {}
    for p in P_LEVELS:
        for B in BUDGETS:
            ok = []
            for seed in SEEDS:
                b = report["runs"][f"seed {seed} p {p}"]["budgets"][B]
                g, c = b["G"], b["C"]
                if g is None or c is None:                 # n°229: 'no setting within budget' -> no comparison
                    ok.append(None)
                else:
                    ok.append(c["delay_mean"] <= g["delay_mean"] - 1 and c["missed"] <= g["missed"])
            verdicts[f"p {p} B {B}"] = "undefined (a mechanism has no setting within budget)" if None in ok else all(ok)
    report["cusum_better_at_budget"] = verdicts
    # paired sign test per world at the chosen settings: net G vs C
    st = {}
    for key, r in report["runs"].items():
        gs, cs = settings["G"]["setting"], settings["C"]["setting"]
        w_ = sum(x["score"][cs]["net"] > x["score"][gs]["net"] for x in r["per_world"])
        l_ = sum(x["score"][cs]["net"] < x["score"][gs]["net"] for x in r["per_world"])
        st[key] = {"C_better": w_, "G_better": l_, "tied": len(r["per_world"]) - w_ - l_, "p": sign_test(w_, l_)}
    report["net_C_vs_G_chosen"] = st
    # POST-HOC, information only (not in n°229): a CUSUM given the TRUE exception rate p (an oracle), to see how much of
    # CUSUM's weakness comes from estimating e online
    oracle = {}
    for p in P_LEVELS:
        for seed in SEEDS:
            ws = worlds(seed, p, a.worlds)
            om = {f"C* h={h:g}": (lambda h=h, p=p: C(h, future_e=p)) for h in C_H}
            rows = {lab: [] for lab in om}
            for wd in ws:
                sc = score(wd, run(wd, om), list(om))
                for lab in om:
                    rows[lab].append(sc[lab])
            oracle[f"seed {seed} p {p}"] = {lab: {"net": sum(r["net"] for r in rr), "fa_per_world": round(sum(r["useless"] for r in rr) / len(rr), 3),
                                                  "delay_mean": round(sum(r["delay_counted"] for r in rr) / len(rr), 2),
                                                  "missed": sum(r["censored"] for r in rr), "wrong": sum(r["wrong"] for r in rr)}
                                            for lab, rr in rows.items()}
    report["posthoc_oracle_e"] = oracle
    gdiff = subprocess.run(["git", "diff", "--name-only", "origin/main", "--", "grandnexus"], cwd=ROOT,
                           capture_output=True, text=True).stdout.split()
    report["checks"] = {"K1_same_before_all_pairs": k1_ok, "K2_lookahead_pairs_broken": k2,
                        "K2": all(v > 0 for v in k2.values()), "K3_core_unchanged": not gdiff}
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"settings": {k: v["setting"] for k, v in settings.items()}, "checks": report["checks"],
                      "cusum_better_at_budget": verdicts, "net_C_vs_G_chosen": st}, indent=1, default=str))
    print(f"written {OUT.relative_to(ROOT)} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
