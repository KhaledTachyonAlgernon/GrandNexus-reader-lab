#!/usr/bin/env python
"""
Harder worlds for hypothesis revision (logbook 231-232, sandbox, development seeds 5 and 11 only; 67 and 89 refused).
Offline, structured facts, 0 API call.

Families (exact allocation over 100 worlds): stable 0-19, transient burst 20-49 (L = 1..6), full durable change 50-64,
partial change 65-84 (rule stops holding, 50/50), relapse 85-99 (opposite rule for d observations, then the old one).
Mechanisms (fixed settings): G = induce_revising k = 3 (the engine), W = window 3, C = CUSUM h = 3 with the noise
estimate updated on every observation, Cf = the same CUSUM whose estimate is frozen after each role's first P0 = 8
observations (Dot's variant), current = no revision. Each predicts before the value is revealed.

    python -W ignore tools/revision_worlds2.py               # families, criteria, curve, paired case, noise trace
    python -W ignore tools/revision_worlds2.py --consistency # K0: G k=3 = LivingMemory revision (slow)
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
from living_bench import ROLES                                                                 # noqa: E402
from living_open import sign_test                                                              # noqa: E402
from revision_cusum import G, W, Current, yn                                                   # noqa: E402

SEEDS, REFUSED = (5, 11), (67, 89)
P_LEVELS = (0.10, 0.25)
N_WORLDS, N_ROLES, PER_ROLE, P0 = 100, 4, 36, 8
FAMILIES = [("stable", range(0, 20)), ("transient", range(20, 50)), ("full", range(50, 65)), ("partial", range(65, 85)),
            ("relapse", range(85, 100))]
OUT = ROOT / "tests_lab" / "resultats" / "living" / "revision_worlds2_dev.json"
MAIN = ("G k=3", "W w=3", "C h=3", "Cf h=3", "current")


def family_of(w):
    return next(f for f, r in FAMILIES if w in r)


# ---- CUSUM with an optional frozen noise estimate
class CF:
    """n°229's CUSUM; p0 = None: e updated on every observation (C); p0 = 8: e counts only each role's first p0
    observations, then stays frozen (Cf). future_e: mutant look-ahead (K check of the paired case)."""

    def __init__(self, h, p0=None, future_e=None):
        self.hth, self.p0, self.future_e = h, p0, future_e
        self.h, self.held, self.S, self.judged, self.contra = {}, {}, {}, 0, 0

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
        if self.p0 is None or len(hist) <= self.p0:          # the estimate's counts
            self.judged += 1
            self.contra += contra
        llr = math.log((1 - e) / e) if contra else math.log(e / (1 - e))
        self.S[r] = max(0.0, self.S[r] + llr)
        if self.S[r] >= self.hth:
            self.held[r], self.S[r] = not self.held[r], 0.0


def makers(sweep=False):
    if not sweep:
        return {"G k=3": lambda: G(3), "W w=3": lambda: W(3), "C h=3": lambda: CF(3.0), "Cf h=3": lambda: CF(3.0, P0),
                "current": Current}
    out = {f"G k={k}": (lambda k=k: G(k)) for k in (2, 3, 4, 5)}
    out.update({f"W w={w}": (lambda w=w: W(w)) for w in (3, 5, 7, 9)})
    hs = [x / 2 for x in range(3, 17)]
    out.update({f"C h={h:g}": (lambda h=h: CF(h)) for h in hs})
    out.update({f"Cf h={h:g}": (lambda h=h: CF(h, P0)) for h in hs})
    out["current"] = Current
    return out


# ---- worlds
def world(seed, p, w):
    rng = random.Random(seed * 100003 + 231000 + w)
    fam = family_of(w)
    roles = rng.sample(ROLES, N_ROLES)
    pols = [True, True, False, False]
    rng.shuffle(pols)
    active = rng.randrange(N_ROLES)
    meta = {"family": fam, "active": active if fam != "stable" else None}
    if fam == "transient":
        meta["L"] = 1 + (w - 20) // 5
        meta["e"] = rng.randint(10, 26)
    elif fam in ("full", "partial"):
        meta["c"] = rng.randint(10, 16)
    elif fam == "relapse":
        meta["c"], meta["d"] = rng.randint(10, 14), rng.randint(6, 12)
    noise = random.Random(seed * 100003 + 231000 + w + 555555)
    vals = {}
    for i in range(N_ROLES):
        flips = [noise.random() < p for _ in range(PER_ROLE)]
        coin = [noise.random() < 0.5 for _ in range(PER_ROLE)]
        v = []
        for j in range(PER_ROLE):
            base = pols[i]
            if i == active and fam != "stable":
                if fam == "transient" and meta["e"] <= j < meta["e"] + meta["L"]:
                    v.append(not pols[i])
                    continue
                if fam == "full" and j >= meta["c"]:
                    base = not pols[i]
                if fam == "relapse" and meta["c"] <= j < meta["c"] + meta["d"]:
                    base = not pols[i]
                if fam == "partial" and j >= meta["c"]:
                    v.append(coin[j])
                    continue
            v.append(base != flips[j])
        vals[i] = v
    order = [i for i in range(N_ROLES) for _ in range(PER_ROLE)]
    rng.shuffle(order)
    names = rng.sample(RM.NAMES, N_ROLES * PER_ROLE)
    count, steps = [0] * N_ROLES, []
    for k, i in enumerate(order):
        steps.append({"name": names[k], "role": roles[i], "ri": i, "j": count[i], "value": vals[i][count[i]]})
        count[i] += 1
    return {"w": w, "seed": seed, "p": p, "roles": roles, "pols": pols, **meta, "steps": steps}


def pair(seed, p, i):
    """Dot's paired case: same observations up to a burst of L at c (included); A: old rule resumes, B: change persists."""
    rng = random.Random(seed * 100003 + 232000 + i)
    L = (2, 3, 4, 5, 6)[i // 8]
    base = world(seed, p, 50 + rng.randrange(15))            # a full-change world as the base
    c, a, pol = base["c"], base["active"], base["pols"][base["active"]]
    noise = random.Random(seed * 100003 + 232000 + i + 999)
    flips = [noise.random() < p for _ in range(PER_ROLE)]
    out = {}
    for tag, resume in (("A", True), ("B", False)):
        v = []
        for j in range(PER_ROLE):
            if c <= j < c + L:
                v.append(not pol)
                continue
            b = pol if j < c or resume else not pol
            v.append(b != flips[j])
        steps = [dict(s, value=v[s["j"]]) if s["ri"] == a else dict(s) for s in base["steps"]]
        out[tag] = dict(base, steps=steps)
    first_post = next(k for k, s in enumerate(base["steps"]) if s["ri"] == a and s["j"] == c + L)
    burst_end = next(k for k, s in enumerate(base["steps"]) if s["ri"] == a and s["j"] == c + L - 1)
    return out, L, burst_end, first_post


def content_sha(ws):
    return RM.content_sha(ws)


# ---- running and scoring
def run(wd, mk):
    ms = {k: f() for k, f in mk.items()}
    preds, e_end = [], {}
    for st in wd["steps"]:
        preds.append({k: m.predict(st) for k, m in ms.items()})
        for m in ms.values():
            m.observe(st)
    for k, m in ms.items():
        if isinstance(m, CF):
            e_end[k] = m.e()
    return preds, e_end


def seg_delay(ps, start, end, target):
    """Observations after start until the prediction is target and stays so up to end (exclusive); None if never."""
    for k in range(start, end):
        if all(ps[x] == target for x in range(k, end)):
            return k - start
    return None


def score(wd, preds, labels):
    out = {}
    fam, a = wd["family"], wd["active"]
    for lab in labels:
        r = {"right": 0, "wrong": 0, "abstain": 0, "false_rev": 0, "missed": 0, "partial_changes": None}
        for i in range(N_ROLES):
            idx = [k for k, s in enumerate(wd["steps"]) if s["ri"] == i]
            ps = [preds[k][lab] for k in idx]
            gold = [yn(wd["steps"][k]["value"]) for k in idx]
            for x, g in zip(ps, gold):
                r["abstain" if x is None else ("right" if x == g else "wrong")] += 1
            given = [x for x in ps if x is not None]
            sw = sum(x != y for x, y in zip(given, given[1:]))
            if i != a or fam == "stable":
                r["false_rev"] += sw
                continue
            old, new = yn(wd["pols"][i]), yn(not wd["pols"][i])
            if fam == "transient":
                r["false_rev"] += sw
            elif fam == "full":
                r["false_rev"] += max(0, sw - 1)
                d = seg_delay(ps, wd["c"], PER_ROLE, new)
                r["missed"] += d is None
                r["delay"] = PER_ROLE - wd["c"] if d is None else d
            elif fam == "relapse":
                r["false_rev"] += max(0, sw - 2)
                ret = wd["c"] + wd["d"]
                d1 = seg_delay(ps, wd["c"], ret, new)
                d2 = seg_delay(ps, ret, PER_ROLE, old)
                r["missed"] += (d1 is None) + (d2 is None)
                r["delay"] = wd["d"] if d1 is None else d1
                r["delay_return"] = PER_ROLE - ret if d2 is None else d2
            elif fam == "partial":
                r["partial_changes"] = sw
                after = [(x, g) for x, g in zip(ps[wd["c"]:], gold[wd["c"]:])]
                r["partial_net_after"] = sum((x == g) - (x != g) for x, g in after if x is not None)
                r["partial_abstain_after"] = sum(x is None for x, _g in after)
        r["net"] = r["right"] - r["wrong"]
        out[lab] = r
    return out


def agg(rows, lab):
    rs = [r[lab] for r in rows]
    o = {k: sum(r[k] for r in rs) for k in ("right", "wrong", "abstain", "net", "false_rev", "missed")}
    o["worlds"] = len(rs)
    o["net_per_world"] = round(o["net"] / len(rs), 3) if rs else None
    o["false_rev_per_world"] = round(o["false_rev"] / len(rs), 3) if rs else None
    ds = [r["delay"] for r in rs if "delay" in r]
    if ds:
        o["delay_mean"], o["delay_median"] = round(sum(ds) / len(ds), 2), statistics.median(ds)
    dr = [r["delay_return"] for r in rs if "delay_return" in r]
    if dr:
        o["delay_return_mean"] = round(sum(dr) / len(dr), 2)
    pn = [r["partial_net_after"] for r in rs if "partial_net_after" in r]
    if pn:
        o["partial_net_after"] = sum(pn)
        o["partial_abstain_after"] = sum(r.get("partial_abstain_after", 0) for r in rs)
        o["partial_changes"] = sum(r["partial_changes"] or 0 for r in rs)
    return o


def criteria(rows_all, rows_stable, lab, ref="G k=3"):
    d = [r[lab]["net"] - r[ref]["net"] for r in rows_all]
    w_, l_ = sum(x > 0 for x in d), sum(x < 0 for x in d)
    gain = sum(d) / len(d)
    ds = [r[lab]["net"] - r[ref]["net"] for r in rows_stable]
    fs = [r[lab]["false_rev"] - r[ref]["false_rev"] for r in rows_stable]
    c1 = gain >= 1.0 and w_ > l_ and sign_test(w_, l_) < 0.05
    c2 = sum(ds) / len(ds) >= -0.5 and sum(fs) / len(fs) <= 0.25
    return {"gain_per_world": round(gain, 3), "better_worse": [w_, l_], "p": sign_test(w_, l_),
            "stable_net_diff_per_world": round(sum(ds) / len(ds), 3), "stable_false_rev_diff_per_world": round(sum(fs) / len(fs), 3),
            "gain_ok": c1, "stable_ok": c2}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--consistency", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    if a.consistency:                                         # K0: 10 worlds per family, seed and p
        bad = tot = 0
        for seed in SEEDS:
            for p in P_LEVELS:
                for f, rng_ in FAMILIES:
                    for w in list(rng_)[:10]:
                        wd = world(seed, p, w)
                        RM.N_ROLES, RM.PER_ROLE = N_ROLES, PER_ROLE
                        ref = RM.run_world(wd)["preds"]
                        mine, _ = run(wd, {"G": lambda: G(3)})
                        tot += len(ref)
                        bad += sum(r["revising"] != m["G"] for r, m in zip(ref, mine))
                print(f"K0 seed {seed} p {p}: {bad} mismatches / {tot} ({time.time() - t0:.0f} s)", flush=True)
        print(f"K0 {'PASS' if bad == 0 else 'FAIL'}: {bad} / {tot}")
        return 0 if bad == 0 else 1

    mk, mks = makers(), makers(sweep=True)
    report = {"logbook": "231-232", "per_role": PER_ROLE, "p0": P0, "runs": {}}
    k_pair, k_look, k_inf = True, {}, True
    for p in P_LEVELS:
        for seed in SEEDS:
            ws = [world(seed, p, w) for w in range(N_WORLDS)]
            rows, rows_s, e_tr = [], [], {}
            for wd in ws:
                pr, e_end = run(wd, mk)
                rows.append(score(wd, pr, MAIN))
                rows_s.append(score(wd, run(wd, mks)[0], list(mks)))
                e_tr.setdefault(wd["family"], []).append(e_end)
                if wd["w"] % 10 == 0:                         # Cf with P0 = infinity is C (same code path)
                    p1, _ = run(wd, {"x": lambda: CF(3.0), "y": lambda: CF(3.0, 10 ** 9)})
                    k_inf &= all(q["x"] == q["y"] for q in p1)
            fams = {}
            for f, rng_ in FAMILIES:
                rs = [rows[w] for w in rng_]
                fams[f] = {lab: agg(rs, lab) for lab in MAIN}
            allf = {lab: agg(rows, lab) for lab in MAIN}
            crit = {lab: criteria(rows, rows[0:20], lab) for lab in MAIN if lab != "G k=3"}
            noise = {f: {k: round(statistics.mean(x[k] for x in v), 4) for k in ("C h=3", "Cf h=3")} for f, v in e_tr.items()}
            # curve over full + relapse ruptures (secondary)
            curve = {}
            for lab in mks:
                rr = [r[lab] for r in rows_s]
                ds = [r["delay"] for r in rr if "delay" in r]
                curve[lab] = {"false_rev_per_world": round(sum(r["false_rev"] for r in rr) / len(rr), 3),
                              "delay_mean": round(sum(ds) / len(ds), 2), "missed": sum(r["missed"] for r in rr),
                              "net": sum(r["net"] for r in rr)}
            budgets = {}
            for B in (0.25, 0.5, 1.0, 2.0):
                budgets[B] = {}
                for fam_ in ("G", "W", "C", "Cf"):
                    ok = [lab for lab in mks if lab.split()[0] == fam_ and curve[lab]["false_rev_per_world"] <= B]
                    best = min(ok, key=lambda x: (curve[x]["delay_mean"], curve[x]["missed"])) if ok else None
                    budgets[B][fam_] = None if best is None else {"setting": best, **curve[best]}
            # Dot's paired case
            prs = []
            look_broken = 0
            for i in range(40):
                pw, L, be, fp = pair(seed, p, i)
                (pa, _), (pb, _) = run(pw["A"], mk), run(pw["B"], mk)
                rec = {"L": L}
                for lab in MAIN:
                    same = all(pa[k][lab] == pb[k][lab] for k in range(fp + 1))
                    k_pair &= same
                    div = next((k for k in range(len(pa)) if pa[k][lab] != pb[k][lab]), None)
                    expl = [(s["name"], s["value"], pw["B"]["steps"][k]["value"]) for k, s in enumerate(pw["A"]["steps"])
                            if div is not None and be < k < div and s["ri"] == pw["A"]["active"]]
                    net = 0
                    for tag, pp in (("A", pa), ("B", pb)):
                        for k in range(be + 1, len(pp)):
                            x, g = pp[k][lab], yn(pw[tag]["steps"][k]["value"])
                            net += 0 if x is None else (1 if x == g else -1)
                    rec[lab] = {"same_before": same, "diverge_after_obs": None if div is None else len(expl),
                                "explained_by": expl[:6], "net": net}
                prs.append(rec)
                ea = {t: sum(s["value"] != pw[t]["pols"][s["ri"]] for s in pw[t]["steps"]) / len(pw[t]["steps"]) for t in "AB"}
                qa, _ = run(pw["A"], {"M": lambda: CF(3.0, future_e=min(0.45, max(0.02, ea["A"])))})
                qb, _ = run(pw["B"], {"M": lambda: CF(3.0, future_e=min(0.45, max(0.02, ea["B"])))})
                look_broken += any(qa[k]["M"] != qb[k]["M"] for k in range(fp + 1))
            k_look[f"{seed}/{p}"] = look_broken
            pair_sum = {}
            for lab in MAIN:
                pair_sum[lab] = {"same_before": sum(r[lab]["same_before"] for r in prs), "net": sum(r[lab]["net"] for r in prs),
                                 "diverged": sum(r[lab]["diverge_after_obs"] is not None for r in prs),
                                 "diverge_median": statistics.median([r[lab]["diverge_after_obs"] for r in prs
                                                                      if r[lab]["diverge_after_obs"] is not None] or [None])}
                if lab != "G k=3":
                    w_ = sum(r[lab]["net"] > r["G k=3"]["net"] for r in prs)
                    l_ = sum(r[lab]["net"] < r["G k=3"]["net"] for r in prs)
                    pair_sum[lab]["vs_G_better_worse_p"] = [w_, l_, sign_test(w_, l_)]
            pair_sum["by_L"] = {L: {lab: sum(r[lab]["net"] for r in prs if r["L"] == L) for lab in MAIN} for L in (2, 3, 4, 5, 6)}
            pair_sum["example"] = next((r for r in prs if r["L"] == 3), None)
            key = f"seed {seed} p {p}"
            report["runs"][key] = {"sha": content_sha(ws), "all": allf, "families": fams, "criteria": crit, "noise_estimate_end": noise,
                                   "curve": curve, "budgets": budgets, "paired": pair_sum,
                                   "per_world": [{"w": wd["w"], "family": wd["family"], **{lab: {k: rows[n][lab][k] for k in
                                                 ("right", "wrong", "abstain", "net", "false_rev", "missed")} for lab in MAIN}}
                                                 for n, wd in enumerate(ws)]}
            print(f"{key} sha {content_sha(ws)} ({time.time() - t0:.0f} s)", flush=True)
    stands = {}
    for p in P_LEVELS:
        for lab in MAIN:
            if lab == "G k=3":
                continue
            cs = [report["runs"][f"seed {s} p {p}"]["criteria"][lab] for s in SEEDS]
            stands[f"p {p} {lab}"] = all(c["gain_ok"] and c["stable_ok"] for c in cs)
    report["stands_out"] = stands
    gdiff = subprocess.run(["git", "diff", "--name-only", "origin/main", "--", "grandnexus"], cwd=ROOT, capture_output=True,
                           text=True).stdout.split()
    report["checks"] = {"paired_same_before": k_pair, "lookahead_broken": k_look, "lookahead_ok": all(v > 0 for v in k_look.values()),
                        "Cf_inf_equals_C": k_inf, "core_unchanged": not gdiff}
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"stands_out": stands, "checks": report["checks"]}, indent=1))
    print(f"written {OUT.relative_to(ROOT)} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    if any(s in REFUSED for s in SEEDS):
        raise SystemExit("refused seed")
    sys.exit(main())
