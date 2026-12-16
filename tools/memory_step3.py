#!/usr/bin/env python
"""
Logbook 254 (step 3 of the write-path repair): grouped rebuild of the premise index (LivingMemory.premise_rebuild =
"grouped") vs the current ON rebuild ("per_write", after S0), on the frozen n°242 sequences (aggregate sha
261cc9d04facc99e). Offline, 0 API call, development seeds 5 and 11 only (67 and 89 reserved), no size above 1,000.

Per cell (F-nx and H1-nx at 300 and 1,000, seeds 5 and 11), on the identical sequence:
  - FULL, OFF, ON-grouped, ON-per_write by memory_scale.run_cell (n°242's harness: totals, contexts, query p50, peak
    RSS; 3 repetitions unless repetition 1 exceeds 5 minutes; cap 900 s per repetition; FULL repetition 1 = verdict
    reference);
  - one instrumented repetition of ON-per_write and ON-grouped (n°251's exclusive-time profile, cap 900 s), with the
    component final_check (the final check's own bookkeeping: grouping, pure-literal reduction) and the final routes.
The grouped mode is set in the cell's own process (LivingMemory.__init__ patched there); grandnexus/ is not changed.

  python -W ignore tools/memory_step3.py --check                                   # bench check, N = 150 (non-trial)
  python -W ignore tools/memory_step3.py --run --expect-sha 261cc9d04facc99e       # the 8 cells, then the report
  python -W ignore tools/memory_step3.py --report                                  # recompute the report
  python -W ignore tools/memory_step3.py --grouped-run SCRIPT [ARGS...]            # run a script with grouped as default
"""
from __future__ import annotations

import argparse
import json
import pathlib
import runpy
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import memory_scale as MS                                     # noqa: E402  (frozen generator and harness of n°242)
import memory_profile as MP                                   # noqa: E402  (n°251's exclusive-time profile)
import memory_scale_report as MR                              # noqa: E402  (n°242's comparison rules)

OUT = ROOT / "tests_lab" / "resultats" / "living" / "memory_step3"
CELLS = [(c, n, s) for c, n in (("F", 300), ("F", 1000), ("H1", 300), ("H1", 1000)) for s in (5, 11)]
STRATEGIES = ("FULL", "OFF", "ON_grouped", "ON_per_write")
CAP, FIVE_MIN = 900.0, 300.0


def set_grouped() -> None:
    """In THIS process only: the living memory's premise index is rebuilt in grouped mode."""
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.memory import living as ML
    ML.Memory.rebuild = ML.Structured.rebuild = "grouped"
    init = LivingMemory.__init__

    def g(self, *a, **k):
        init(self, *a, **k)
        self.premise_rebuild = "grouped"
    LivingMemory.__init__ = g


def final_spy() -> list:
    from grandnexus.memory.living import PremiseIndex
    finals = []
    f = PremiseIndex.final_check

    def g(self):
        r = f(self)
        finals.append({k: v for k, v in r.items() if k != "seconds"})
        return r
    PremiseIndex.final_check = g
    return finals


def summarise_finals(finals: list) -> dict:
    out = {"n": len(finals), "routes": {}, "outcomes": {}, "engine_checks": sum(f["engine_checks"] for f in finals),
           "trivial_parts": sum(f["trivial"] for f in finals), "parts": sum(f["parts"] for f in finals)}
    for f in finals:
        k = f["route"] + (f":{f['reason']}" if f["reason"] else "")
        out["routes"][k] = out["routes"].get(k, 0) + 1
        out["outcomes"][f["outcome"]] = out["outcomes"].get(f["outcome"], 0) + 1
    return out


def cell(spec: dict) -> dict:
    grouped = spec["mode"] == "grouped"
    if grouped:
        set_grouped()
    finals = final_spy() if spec["strategy"] == "ON" else []
    if spec["kind"] == "scale":
        r = MS.run_cell(spec["cond"], "nx", spec["n"], spec["seed"], spec["strategy"], False, spec.get("rows_path"))
    else:
        from grandnexus.memory.living import Memory, PremiseIndex

        class Prof(MP.Prof):                                 # + the final check's own time (component final_check)
            def __init__(self):                              # and the index construction loop (index_structures)
                super().__init__()
                self.wrap(PremiseIndex, "final_check", "final_check")
                self.wrap(PremiseIndex, "begin_rebuild", "index_structures")
                self.wrap(Memory, "premise_index", "index_structures")
        MP.Prof = Prof
        r = MP.run_cell(spec["cond"], spec["n"], spec["seed"], spec.get("snap"))
    r["mode"] = spec["mode"]
    r["finals"] = summarise_finals(finals)
    return r


def one(spec: dict, timeout: float = CAP) -> dict:
    snap = spec.get("snap")
    cmd = [sys.executable, "-W", "ignore", str(pathlib.Path(__file__).resolve()), "--cell", json.dumps(spec)]
    t = time.perf_counter()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    except subprocess.TimeoutExpired:
        r = {"status": "budget_exceeded"}
        if snap and pathlib.Path(snap).exists():
            r = {**json.loads(pathlib.Path(snap).read_text(encoding="utf-8")), "status": "budget_exceeded", "partial": True}
        r["wall"] = round(time.perf_counter() - t, 1)
        return r
    if p.returncode != 0:
        return {"status": "error", "stderr": p.stderr[-3000:], "wall": round(time.perf_counter() - t, 1)}
    r = json.loads(p.stdout.strip().splitlines()[-1])
    r["status"] = "ok"
    r["wall"] = round(time.perf_counter() - t, 1)
    return r


def run_strategy(cond, n, seed, strat, out_dir: pathlib.Path) -> dict:
    """n°242's repetition rule on one strategy of one cell."""
    strategy, mode = ("ON", strat.split("_", 1)[1]) if strat.startswith("ON_") else (strat, "per_write")
    spec = {"kind": "scale", "cond": cond, "n": n, "seed": seed, "strategy": strategy, "mode": mode}
    rows_path = out_dir / f"{cond}-nx-{n}-{seed}-{strat}.rows.jsonl"
    reps = [one({**spec, "rows_path": str(rows_path)})]
    if reps[0]["status"] != "ok" and rows_path.exists():
        reps[0]["rows"] = [json.loads(l) for l in rows_path.read_text(encoding="utf-8").splitlines() if l]
    if reps[0]["status"] == "ok" and reps[0]["wall"] <= FIVE_MIN:
        reps += [one(spec), one(spec)]
        for r in reps[1:]:
            r.pop("rows", None)
    status = "budget_exceeded" if any(r["status"] == "budget_exceeded" for r in reps) else \
        ("error" if any(r["status"] == "error" for r in reps) else "ok")
    return {"cond": cond, "reader": "nx", "n": n, "seed": seed, "strategy": strat, "status": status, "reps": reps,
            "n_reps": len(reps), "rep_note": "3/3" if len(reps) == 3 else "1/3 repetition, variability not measured"}


def run_profile(cond, n, seed, mode, out_dir: pathlib.Path) -> dict:
    snap = out_dir / f"{cond}-nx-{n}-{seed}-profile-{mode}.partial.json"
    r = one({"kind": "profile", "cond": cond, "n": n, "seed": seed, "strategy": "ON", "mode": mode, "snap": str(snap)})
    r.setdefault("partial", r["status"] != "ok")
    if snap.exists():
        snap.unlink()
    return r


# ------------------------------------------------------------------------------------------------ report
def rows_of(rec):
    return (rec.get("reps") or [{}])[0].get("rows") or []


def verdicts(R: dict, cond, n, seed) -> dict:
    full = {r["i"]: r["answer"] for r in rows_of(R.get((cond, n, seed, "FULL"), {}))}
    out = {}
    for strat in ("ON_grouped", "ON_per_write", "OFF"):
        rows = {r["i"]: r for r in rows_of(R.get((cond, n, seed, strat), {}))}
        common = [i for i in rows if i in full]
        diff = [i for i in common if rows[i]["answer"] != full[i]]
        masked = [i for i in common if full[i] == "contradictory" and rows[i]["answer"] != "contradictory"]
        routes = {}
        for i in rows:
            routes[rows[i]["route"]] = routes.get(rows[i]["route"], 0) + 1
        out[strat] = {"answered": len(rows), "compared_with_full": len(common), "differ_from_full": len(diff),
                      "masked_contradictions": len(masked), "routes": routes}
    g = {r["i"]: r["answer"] for r in rows_of(R.get((cond, n, seed, "ON_grouped"), {}))}
    w = {r["i"]: r["answer"] for r in rows_of(R.get((cond, n, seed, "ON_per_write"), {}))}
    common = [i for i in g if i in w]
    out["grouped_vs_per_write"] = {"compared": len(common), "differ": sum(g[i] != w[i] for i in common)}
    return out


def perf(R: dict, cond, n, seed) -> dict:
    g, w = R.get((cond, n, seed, "ON_grouped")), R.get((cond, n, seed, "ON_per_write"))
    F, O = R.get((cond, n, seed, "FULL")), R.get((cond, n, seed, "OFF"))
    out = {"grouped_vs_per_write": {}}
    for f, name in ((lambda x: x["total"], "total"),) + tuple(
            ((lambda k: (lambda x: x["times"][k]))(k), k) for k in ("build", "index_build", "write_live", "retract",
                                                                    "query", "save", "reload")):
        a, na = MR.stat(g, f)
        b, nb = MR.stat(w, f)
        out["grouped_vs_per_write"][name] = {"grouped": a, "per_write": b, "notes": [na, nb],
                                             "gain_s": None if a is None or b is None else round(b - a, 4),
                                             "ratio": None if not a or not b else round(a / b, 4)}
    for label, on in (("grouped", g), ("per_write", w)):
        crit = {}
        if cond == "F" and n >= 1000:
            crit["S2"] = MR.compare("S2", on, F, lambda x: x["query_p50"])
            crit["S3"] = MR.compare("S3", on, F, lambda x: x["total"])
        crit["S5"] = MR.compare("S5", on, O, lambda x: x["rss_peak_kb"])
        if cond == "F":
            crit["S6"] = MR.compare("S6", on, O, lambda x: x["times"]["retract"] + x["times"]["reload"])
        if cond != "F" and n >= 1000:
            crit["S8"] = MR.compare("S8", on, F, lambda x: x["total"])
        out[label] = crit
    return out


def profile_summary(p: dict) -> dict:
    if not p or p.get("status") == "error" or "table" not in p:
        return {"status": (p or {}).get("status", "missing")}
    T = p["table"]
    comps = sorted({c for d in T.values() for c in d})
    return {"status": p["status"], "partial": p.get("partial"), "total": p["total"], "contexts": p["contexts"],
            "unattributed_share": p["unattributed_share"], "checks_match": p["checks_match"],
            "by_context": {ctx: {c: round(T[ctx].get(c, 0.0), 4) for c in comps if T[ctx].get(c, 0.0)} for ctx in T},
            "rebuilds": p["extra"]["rebuilds"], "r_touche": p["extra"]["r_touche"], "r_mono": p["extra"]["r_mono"],
            "fallbacks": p["extra"]["fallbacks"], "finals": p.get("finals")}


def report() -> dict:
    R, P = {}, {}
    for f in sorted(OUT.glob("*.json")):
        if f.name.endswith(".partial.json"):
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        if "-profile-" in f.name:
            P[(r["cond"], r["n"], r["seed"], r["mode"])] = r
        else:
            R[(r["cond"], r["n"], r["seed"], r["strategy"])] = r
    cells = {}
    for cond, n, seed in CELLS:
        k = f"{cond}-nx-{n}-s{seed}"
        if not any(x[:3] == (cond, n, seed) for x in R):
            continue
        cells[k] = {"status": {s: R.get((cond, n, seed, s), {}).get("status", "missing") for s in STRATEGIES},
                    "verdicts": verdicts(R, cond, n, seed), "perf": perf(R, cond, n, seed),
                    "finals_scale": {s: (R.get((cond, n, seed, s), {}).get("reps") or [{}])[0].get("finals")
                                     for s in ("ON_grouped", "ON_per_write")},
                    "profile": {m: profile_summary(P.get((cond, n, seed, m))) for m in ("per_write", "grouped")}}
    g1 = all(c["verdicts"]["ON_grouped"]["differ_from_full"] == 0 and c["verdicts"]["ON_grouped"]["masked_contradictions"] == 0
             and c["verdicts"]["grouped_vs_per_write"]["differ"] == 0 for c in cells.values())
    return {"cells": cells, "G1_verdicts": "PASS" if g1 and len(cells) == len(CELLS) else
            ("FAIL" if not g1 else "incomplete")}


# ------------------------------------------------------------------------------------------------ driver
def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--grouped-run"]:                   # non-regression under grouped, in this process only
        set_grouped()
        sys.argv = argv[1:]
        runpy.run_path(argv[1], run_name="__main__")
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cell")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--expect-sha")
    a = ap.parse_args(argv)
    if a.cell:
        print(json.dumps(cell(json.loads(a.cell))))
        return 0
    if a.check:                                         # NON-trial size (150), seed 5: the harness works in both modes
        d = pathlib.Path(tempfile.mkdtemp())
        ok = True
        for cond in ("F", "H1"):
            rec = {s: run_strategy(cond, 150, 5, s, d) for s in STRATEGIES}
            full = {r["i"]: r["answer"] for r in rows_of(rec["FULL"])}
            g = {r["i"]: r["answer"] for r in rows_of(rec["ON_grouped"])}
            w = {r["i"]: r["answer"] for r in rows_of(rec["ON_per_write"])}
            prof = {m: run_profile(cond, 150, 5, m, d) for m in ("per_write", "grouped")}
            fin = rec["ON_grouped"]["reps"][0].get("finals", {})
            same = g == full == w and len(full) > 0
            valid = all(p.get("unattributed_share") is not None and p["unattributed_share"] <= MP.UNATTRIBUTED_MAX
                        and p["checks_match"] for p in prof.values())
            print(json.dumps({"cell": f"{cond}-nx-150-s5", "verdicts_equal": same, "questions": len(full),
                              "totals": {s: rec[s]["reps"][0].get("total") for s in STRATEGIES},
                              "finals": fin, "profiles_valid": valid,
                              "profile_unattributed": {m: p.get("unattributed_share") for m, p in prof.items()},
                              "profile_rebuild_retract": {m: p["contexts"].get("rebuild_retract") for m, p in prof.items()}}))
            ok &= same and valid and fin.get("n", 0) > 0
        print("CHECK PASS" if ok else "CHECK FAIL")
        return 0 if ok else 1
    if a.run:
        agg, _ = MS.aggregate_sha()
        if agg != a.expect_sha:
            print(f"STOP: aggregate sequence sha {agg} != expected {a.expect_sha}")
            return 2
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "grandnexus", "tools/memory_step3.py",
                                "tools/memory_scale.py", "tools/memory_profile.py"], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        print(json.dumps({"executed_commit": head, "uncommitted": dirty or "none", "aggregate_sha": agg}), flush=True)
        OUT.mkdir(parents=True, exist_ok=True)
        for cond, n, seed in CELLS:
            for strat in STRATEGIES:
                path = OUT / f"{cond}-nx-{n}-{seed}-{strat}.json"
                if path.exists():
                    continue
                rec = run_strategy(cond, n, seed, strat, OUT)
                path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
                r0 = rec["reps"][0]
                print(f"{cond}-nx-{n}-{seed}-{strat:13s} {rec['status']:16s} reps {rec['n_reps']} wall {r0.get('wall')} "
                      f"total {r0.get('total')}", flush=True)
            for mode in ("grouped", "per_write"):
                path = OUT / f"{cond}-nx-{n}-{seed}-profile-{mode}.json"
                if path.exists():
                    continue
                r = run_profile(cond, n, seed, mode, OUT)
                r.update({"cond": cond, "n": n, "seed": seed, "mode": mode})
                path.write_text(json.dumps(r) + "\n", encoding="utf-8")
                print(f"{cond}-nx-{n}-{seed}-profile-{mode:9s} {r['status']:16s} wall {r.get('wall')} total {r.get('total')}",
                      flush=True)
    rep = report()
    if rep["cells"]:
        (OUT.parent / "memory_step3_254.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for k, c in rep["cells"].items():
        v = c["verdicts"]
        print(k, json.dumps(c["status"]), "grouped≠FULL", v["ON_grouped"]["differ_from_full"], "masked",
              v["ON_grouped"]["masked_contradictions"], "grouped≠per_write", v["grouped_vs_per_write"]["differ"],
              "total g/w", c["perf"]["grouped_vs_per_write"]["total"]["grouped"],
              c["perf"]["grouped_vs_per_write"]["total"]["per_write"])
    print("G1", rep["G1_verdicts"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
