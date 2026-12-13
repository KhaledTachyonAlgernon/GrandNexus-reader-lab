#!/usr/bin/env python
"""
Confirmation of the context bearer (source or intermediate), logbook 209 (PROPOSED). Offline, 0 API call.
Unit = the learnt situation (its 10 held-out worlds aggregated first). 20 source-borne + 20 intermediate-borne
situations + 5 "both" + 5 "neither". Algorithm frozen: grandnexus/memory/path_mining.bearer_* (n°207-208).

  python -W ignore tools/path_bearer_measure.py --seed 5                       # development
  python -W ignore tools/path_bearer_measure.py --seed 5 --as-L1s              # check that the criteria can fail
  python -W ignore tools/path_bearer_measure.py --seed 83 --dry-run
  python -W ignore tools/path_bearer_measure.py --seed 83 --expect-sha <sha>   # once, after Khaled's go
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from living_bench import DEBUG_SEEDS, USED_SEEDS                                                # noqa: E402
import path_bearer as PB                                                                        # noqa: E402
import path_mining as B                                                                         # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

COUNTS = {"source": 20, "intermediate": 20, "both": 5, "neither": 5}
OFFSETS = (4500, 4700)
G_INT, MAX_LOSS_MEAN, MAX_LOSS_SITS = 50, -10, 2
RESERVED = (67,)
RESULTS_DIR = PB.RESULTS_DIR


def situations(seed: int) -> list:
    rng = random.Random(seed * 7919 + 209)
    out, seen = [], set()
    for typ, n in COUNTS.items():
        for _ in range(n):
            while True:
                t, r1, r2, r3 = rng.sample(B.VERBS, 4)
                d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
                if (t, r1, d1, r2, d2) not in seen:
                    seen.add((t, r1, d1, r2, d2))
                    break
            attr = rng.choice(sorted(PB.ATTRS))
            out.append({"type": typ, "target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3,
                        "attr": attr, "value": rng.choice(PB.ATTRS[attr])})
    return out


def content_sha(seed: int) -> tuple:
    sits = situations(seed)
    h = hashlib.sha256(json.dumps(sits, sort_keys=True).encode())
    nf = ng = 0
    for si, sit in enumerate(sits):
        for off in OFFSETS:
            for w in range(PB.N_DEV):
                wd = PB.make_world(sit, seed * 100000 + si * 1000 + w + off)
                h.update(json.dumps([wd["facts"], sorted(wd["attrs"].items())]).encode())
                nf += len(wd["facts"])
                ng += len(wd["target"])
    return h.hexdigest()[:16], sits, {"facts": nf, "target_links": ng}


def agg(s: dict, L: str) -> dict:
    t = {}
    for d in ("in", "out"):
        for f in ("right", "wrong", "abstain", "missed"):
            t[f"{d}_{f}"] = sum(w[f"{L}_{d}"][f] for w in s["worlds"])
    t["net"] = t["in_right"] + t["out_right"] - t["in_wrong"] - t["out_wrong"]
    return t


def wtl(a: list, b: list) -> dict:
    w = sum(x > y for x, y in zip(a, b))
    l = sum(x < y for x, y in zip(a, b))
    return {"won": w, "tied": len(a) - w - l, "lost": l, "p": PB.sign(w, l)}


def verdict(res: list, L1: str = "L1") -> dict:
    by = {t: [s for s in res if s["type"] == t] for t in COUNTS}
    A = {t: [{L: agg(s, L) for L in ("L1", "L1s", "L2", "L4")} for s in g] for t, g in by.items()}
    if L1 != "L1":                                     # the can-fail check: another learner scored as L1
        A = {t: [dict(a, L1=a[L1]) for a in g] for t, g in A.items()}
    right_key = "bearer_right" if L1 == "L1" else "bearer_right_L1s"
    out = {"situations": {t: len(g) for t, g in by.items()}}
    out["B1"] = {t: sum(s[right_key] for s in by[t]) for t in ("source", "intermediate")}
    out["B1"]["controls_without_context"] = sum(s[right_key] for s in by["both"] + by["neither"])
    out["B1"]["pass"] = (out["B1"]["source"] >= 18 and out["B1"]["intermediate"] >= 18
                         and out["B1"]["controls_without_context"] >= 8)
    for t in ("source", "intermediate"):
        g = A[t]
        s = lambda L, f: sum(a[L][f] for a in g)                                          # noqa: E731
        out[f"B2_{t}"] = {"L1_right_in": s("L1", "in_right"), "L2_right_in": s("L2", "in_right")}
        out[f"B2_{t}"]["pass"] = s("L1", "in_right") >= 0.90 * s("L2", "in_right")
        out[f"B3_{t}"] = {"L1_wrong_out": s("L1", "out_wrong"), "L2_wrong_out": s("L2", "out_wrong"),
                          "net_vs_L2": wtl([a["L1"]["net"] for a in g], [a["L2"]["net"] for a in g])}
        out[f"B3_{t}"]["pass"] = (s("L1", "out_wrong") <= 0.25 * s("L2", "out_wrong")
                                  and out[f"B3_{t}"]["net_vs_L2"]["won"] > out[f"B3_{t}"]["net_vs_L2"]["lost"]
                                  and out[f"B3_{t}"]["net_vs_L2"]["p"] < 0.05)
    gi = [a["L1"]["net"] - a["L1s"]["net"] for a in A["intermediate"]]
    gs = [a["L1"]["net"] - a["L1s"]["net"] for a in A["source"]]
    out["B4_intermediate"] = dict(wtl(gi, [0] * len(gi)), mean_gain=round(sum(gi) / len(gi), 2), per_situation=gi)
    out["B4_intermediate"]["pass"] = (out["B4_intermediate"]["won"] > out["B4_intermediate"]["lost"]
                                      and out["B4_intermediate"]["p"] < 0.05 and out["B4_intermediate"]["mean_gain"] >= G_INT)
    out["B4_source"] = dict(wtl(gs, [0] * len(gs)), mean_gain=round(sum(gs) / len(gs), 2), per_situation=gs)
    out["B4_source"]["pass"] = out["B4_source"]["mean_gain"] >= MAX_LOSS_MEAN and out["B4_source"]["lost"] <= MAX_LOSS_SITS
    tr = {k: sum(s["trace"][k] for s in by["intermediate"]) for k in
          ("cited", "cited_ok", "mixed_evaluated", "mixed_conjectured", "mixed_cite_ok")}
    if L1 != "L1":
        tr = {"cited": None, "note": "citations are L1's only"}
        out["B5"] = dict(tr, **{"pass": False})
    else:
        tr["mixed_abstained"] = tr["mixed_evaluated"] - tr["mixed_conjectured"]
        out["B5"] = dict(tr, **{"pass": tr["cited"] > 0 and tr["cited_ok"] == tr["cited"] and tr["mixed_conjectured"] >= 50
                                and tr["mixed_cite_ok"] == tr["mixed_conjectured"]})          # logbook 211
    sb = lambda L, f: sum(a[L][f] for a in A["both"])                                        # noqa: E731
    silent = sum(1 for a in A["neither"] if a["L1"]["in_right"] + a["L1"]["in_wrong"] + a["L1"]["out_right"] + a["L1"]["out_wrong"] == 0)
    nw = lambda L: sum(a[L]["out_wrong"] + a[L]["in_wrong"] for a in A["neither"])          # noqa: E731
    out["B6"] = {"both_L1": [sb("L1", "in_right"), sb("L1", "in_wrong")], "both_L2": [sb("L2", "in_right"), sb("L2", "in_wrong")],
                 "neither_silent": silent, "neither_wrong_L1": nw("L1"), "neither_wrong_L2": nw("L2")}
    out["B6"]["pass"] = (sb("L1", "in_right") >= 0.90 * sb("L2", "in_right") and sb("L1", "in_wrong") <= 1.10 * sb("L2", "in_wrong")
                         and silent >= 4 and nw("L1") <= nw("L2"))
    out["B7"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    out["B7"]["pass"] = out["B7"]["bad"] == 0
    out["CONFIRMED"] = all(out[k]["pass"] for k in ("B1", "B2_source", "B2_intermediate", "B3_source", "B3_intermediate",
                                                    "B4_intermediate", "B4_source", "B5", "B6", "B7"))
    out["read_together"] = {t: {"bearer_right": out["B1"][t],
                                "right_kept_in_domain": f"{out[f'B2_{t}']['L1_right_in']} / {out[f'B2_{t}']['L2_right_in']}",
                                "errors_avoided_out_of_domain": out[f"B3_{t}"]["L2_wrong_out"] - out[f"B3_{t}"]["L1_wrong_out"]}
                            for t in ("source", "intermediate")}
    return out


def run(seed: int) -> dict:
    t0 = time.time()
    sha, sits, counts = content_sha(seed)
    res = []
    for si, sit in enumerate(sits):
        res.append(PB.run_situation(seed, si, sit, offsets=OFFSETS))
        print(f"  situation {si + 1}/{len(sits)} ({sit['type']}) {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    out = {"seed": seed, "content_sha": sha, "counts": counts, "verdict": verdict(res), "situations": res,
           "seconds": round(time.time() - t0, 1)}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_bearer_measure_seed{seed}.json").write_text(json.dumps(out, indent=1, default=list), encoding="utf-8")
    return out


def show(v: dict) -> None:
    for k in ("B1", "B2_source", "B2_intermediate", "B3_source", "B3_intermediate", "B4_intermediate", "B4_source", "B5", "B6", "B7"):
        d = {a: b for a, b in v[k].items() if a not in ("per_situation",)}
        print(f"{k:<16} {'PASS' if v[k]['pass'] else 'FAIL'}  {d}")
    print(f"read together: {v['read_together']}")
    print("CONFIRMED" if v["CONFIRMED"] else "NOT CONFIRMED")


EST_S_PER_SITUATION = 4.0      # measured on the development seeds (logbook 210), dry run only


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--expect-sha")
    ap.add_argument("--as-L1s", action="store_true", help="development: score the source-only filter as L1 (must fail)")
    a = ap.parse_args()
    s = a.seed
    if s in RESERVED or (s in USED_SEEDS and s not in DEBUG_SEEDS):
        sys.exit(f"seed {s} is reserved or already used")
    if a.dry_run:
        t = time.time()
        sha, sits, c = content_sha(s)
        print(f"seed {s}: {len(sits)} situations {COUNTS} (rules not shown), {PB.N_DEV} dev + {PB.N_HELD} held-out worlds each, "
              f"{len(sits) * (PB.N_DEV + PB.N_HELD)} worlds; {c['facts']} facts, {c['target_links']} target links")
        print(f"content sha {sha} (generation {time.time() - t:.1f} s); estimated run ~{EST_S_PER_SITUATION * len(sits) / 60:.0f} min, 0 API call")
        return
    if a.as_L1s:
        if s not in DEBUG_SEEDS:
            sys.exit("--as-L1s is a development check")
        r = json.loads((RESULTS_DIR / f"path_bearer_measure_seed{s}.json").read_text(encoding="utf-8"))
        show(verdict(r["situations"], L1="L1s"))
        return
    if s not in DEBUG_SEEDS and a.expect_sha != content_sha(s)[0]:
        sys.exit("measurement seed: --expect-sha must be the dry run's sha")
    r = run(s)
    show(r["verdict"])
    print(f"content sha {r['content_sha']}  {r['seconds']} s")


if __name__ == "__main__":
    main()
