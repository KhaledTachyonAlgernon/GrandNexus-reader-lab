#!/usr/bin/env python
"""Logbook 243: report of the scale-up trial (tools/memory_scale.py results), criteria of logbook 242. Offline."""
from __future__ import annotations

import json
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from memory_scale import OUT, SIZES, SEEDS, CONDITIONS          # noqa: E402

GAP = {"S2": (0.15, 0.25), "S3": (0.375, 0.625), "S5": (1.5, 2.5), "S6": (2.25, 3.75), "S8": (0.8, 1.25)}
LIMIT = {"S2": 0.2, "S3": 0.5, "S5": 2.0, "S6": 3.0, "S8": 1.0}


def load():
    R = {}
    for p in sorted(OUT.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        R[(r["cond"], r["reader"], r["n"], r["seed"], r["strategy"])] = r
    return R


def rep_times(r, f):
    ok = [x for x in r.get("reps", []) if x.get("status") == "ok"]
    return [f(x) for x in ok]


def stat(r, f):
    """(value used for comparisons, note): median of 3 complete repetitions, else repetition 1."""
    if not r or r["status"] != "ok":
        return None, (r or {}).get("status", "missing")
    xs = rep_times(r, f)
    if len(xs) == 3:
        return statistics.median(xs), f"3/3 {['%.4g' % x for x in xs]} spread {max(xs) - min(xs):.4g}"
    return xs[0], "1/3 repetition, variability not measured"


def verdict(crit, ratio, single):
    if ratio is None:
        return "inconclusive"
    ok = ratio <= LIMIT[crit]
    lo, hi = GAP[crit]
    if single and lo <= ratio <= hi:
        return ("PASS" if ok else "FAIL") + " (indicative, to confirm)"
    return ("PASS" if ok else "FAIL") + (" (indicative)" if single else "")


def compare(crit, a, b, f):
    va, na = stat(a, f)
    vb, nb = stat(b, f)
    if va is None or vb is None or not vb:
        return {"ratio": None, "verdict": "inconclusive", "notes": [na, nb]}
    single = "1/3" in na or "1/3" in nb
    if single:                                     # compare the first repetitions of both strategies
        va, vb = f(a["reps"][0]), f(b["reps"][0])
    ratio = va / vb
    return {"ratio": round(ratio, 4), "a": round(va, 5), "b": round(vb, 5), "verdict": verdict(crit, ratio, single),
            "notes": [na, nb]}


def main() -> int:
    R = load()
    out = {"cells": {}, "S1": {}, "S1_HX": {}, "S1_trig": {}, "S2": {}, "S3": {}, "S5": {}, "S6": {}, "S8": {},
           "S4": "NOT EVALUATED (10,000 not run)", "S7": "NOT EVALUATED (10,000 not run)", "values": {}}
    for (c, rd, n, s, st), r in sorted(R.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1], kv[0][3], kv[0][4])):
        r0 = (r.get("reps") or [{}])[0]
        out["cells"][f"{c}-{rd}-{n}-s{s}-{st}"] = {"status": r["status"], "reps": len(r.get("reps", [])),
                                                    "note": r.get("rep_note"), "wall_rep1": r0.get("wall"),
                                                    "total_rep1": r0.get("total")}
    for c, readers in CONDITIONS.items():
        for rd in readers:
            for n in SIZES:
                for s in SEEDS:
                    k = f"{c}-{rd}-{n}-s{s}"
                    F, ON, OFF = (R.get((c, rd, n, s, x)) for x in ("FULL", "ON", "OFF"))
                    ref = ((F or {}).get("reps") or [{}])[0].get("rows") if F else None
                    # S1: ON vs FULL on every available verdict
                    if ON and ON.get("reps") and ref is not None:
                        on_rows = ON["reps"][0].get("rows") or []
                        fm = {x["i"]: x["answer"] for x in ref}
                        avail = [x for x in on_rows if x["i"] in fm]
                        mism = [x["i"] for x in avail if x["answer"] != fm[x["i"]]]
                        masked = [x["i"] for x in avail if fm[x["i"]] == "contradictory" and x["answer"] != "contradictory"]
                        off_rows = ((OFF or {}).get("reps") or [{}])[0].get("rows") or []
                        off_m = sum(1 for x in off_rows if x["i"] in fm and x["answer"] != fm[x["i"]])
                        off_masked = sum(1 for x in off_rows if x["i"] in fm and fm[x["i"]] == "contradictory"
                                         and x["answer"] != "contradictory")
                        out["S1"][k] = {"available": len(avail), "of": len(on_rows), "mismatch": len(mism),
                                        "masked": len(masked), "pass": not mism and not masked,
                                        "full_status": F["status"], "on_status": ON["status"],
                                        "off_mismatch": off_m, "off_masked": off_masked,
                                        "full_contradictory": sum(1 for x in ref if x["answer"] == "contradictory")}
                        if c == "HX":
                            q = {x["kind"]: x["answer"] for x in on_rows if x["kind"].startswith("qstar")}
                            init = q.get("qstar_before")
                            done = all(x in q for x in ("qstar_before", "qstar_conflict", "qstar_removed", "qstar_reloaded"))
                            ok = init in ("yes", "no") and q.get("qstar_conflict") == "contradictory" \
                                and q.get("qstar_removed") == init and q.get("qstar_reloaded") == init
                            # a check ON never reached because of the cap is inconclusive, not failed
                            out["S1_HX"][k] = {**q, "pass": ok if done or ON["status"] == "ok" else None}
                    elif ON:
                        out["S1"][k] = {"available": 0, "full_status": (F or {}).get("status"), "on_status": ON["status"],
                                        "pass": None}
                    if ON and ON.get("reps") and ON["reps"][0].get("consistency"):
                        ex = ON["reps"][0]["consistency"]["exhaustive_checks"]
                        out["S1_trig"][k] = {"exhaustive_checks": ex, "exhaustive_s": ON["reps"][0]["consistency"]["exhaustive_s"],
                                             "pass": ex > 0 if c != "F" else ex == 0}
                    elif ON:
                        out["S1_trig"][k] = {"status": ON["status"], "pass": None}
                    if c == "F" and n >= 1000:
                        out["S2"][k] = compare("S2", ON, F, lambda x: x["query_p50"])
                        out["S3"][k] = compare("S3", ON, F, lambda x: x["total"])
                    out["S5"][k] = compare("S5", ON, OFF, lambda x: x["rss_peak_kb"])
                    if c == "F":
                        out["S6"][k] = compare("S6", ON, OFF, lambda x: x["times"]["retract"] + x["times"]["reload"])
                    if c != "F" and n >= 1000:
                        out["S8"][k] = compare("S8", ON, F, lambda x: x["total"])
                    v = {}
                    for st, r in (("ON", ON), ("OFF", OFF), ("FULL", F)):
                        if r and r.get("reps") and r["reps"][0].get("status") == "ok":
                            x = r["reps"][0]
                            v[st] = {"times": x["times"], "total": x["total"], "query_p50": x["query_p50"],
                                     "query_p95": x["query_p95"], "detail_p50": x["detail_p50"],
                                     "rss_kb": x["rss_peak_kb"], "selection": x.get("selection"),
                                     "routes": x.get("routes"), "consistency": x.get("consistency"),
                                     "tracemalloc_kb": r.get("tracemalloc_peak_kb")}
                        elif r:
                            v[st] = {"status": r["status"]}
                    out["values"][k] = v
    path = ROOT / "tests_lab" / "resultats" / "living" / "memory_scale_243.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for crit in ("S1", "S1_HX", "S1_trig", "S2", "S3", "S5", "S6", "S8"):
        print(f"== {crit}")
        for k, x in out[crit].items():
            print(f"  {k:22s} {json.dumps({kk: vv for kk, vv in x.items() if kk != 'notes'})[:220]}")
    print("S4:", out["S4"], "| S7:", out["S7"])
    for k, x in out["cells"].items():
        if x["status"] != "ok" or x["reps"] != 3:
            print("  cell", k, x)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
