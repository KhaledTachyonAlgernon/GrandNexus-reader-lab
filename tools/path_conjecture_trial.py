#!/usr/bin/env python
"""
Prototype checks of path_mining.path_conjecture(lm, ...) (logbook 221-222). Offline, 0 API call, a hand-built development scenario
(dev seed 5): 24 people, family job = pilot / baker (declared exclusive here), 'x mentor y, y help z => x advise z'
true for pilots, learning confounded (mentor joins people of the same job, one cross link kept for a divergence).
Checks T1-T6 and the costs T9; T7 (arch_compare) and T8 (bench reruns) are separate commands (logbook 221).

  python -W ignore tools/path_conjecture_trial.py
"""
from __future__ import annotations

import copy
import json
import pathlib
import random
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from living_bench import NAMES                                                                  # noqa: E402
import path_mining as B                                                                         # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

FAM = {"job": {"values": ["pilot", "baker"], "exclusive": True}}
FAM_DEFAULT = {"job": {"values": ["pilot", "baker"]}}
OUT = ROOT / "tests_lab" / "resultats" / "path_mining" / "path_conjecture_trial.json"


def scenario(seed: int = 5) -> dict:
    rng = random.Random(seed * 7919 + 221)
    people = sorted(n.lower() for n in rng.sample(NAMES, 24))
    order = people[:]
    rng.shuffle(order)
    job = {p: ("pilot" if i % 2 == 0 else "baker") for i, p in enumerate(order)}
    pairs = [(a, b) for a in people for b in people if a != b]
    same = [(a, b) for a, b in pairs if job[a] == job[b]]
    mentor = set(rng.sample(same, 40))
    help_ = set(rng.sample(pairs, 40))
    via = {}
    for x, y in mentor:
        for y2, z in help_:
            if y2 == y and z not in (x, y):
                via.setdefault((x, z), set()).add(y)
    # pairs held out (their advise link never told): one path, two pilot paths, and a cross-link divergence
    one = next(p for p in sorted(via) if job[p[0]] == "pilot" and len(via[p]) == 1)
    def lk(p):                                                   # the told links of a pair's paths
        return {("m", p[0], y) for y in via[p]} | {("h", y, p[1]) for y in via[p]}
    two = next(p for p in sorted(via) if job[p[0]] == "pilot" and p[0] != one[0] and not lk(p) & lk(one))
    y2 = next(y for y in sorted(people) if job[y] == "pilot" and y not in two and y not in via[two] and y not in one
              and (two[0], y) not in mentor and (y, two[1]) not in help_)
    mentor.add((two[0], y2))                                     # a second admissible path for the two-path pair
    help_.add((y2, two[1]))
    via = {}
    for x, y in mentor:
        for yy, z in help_:
            if yy == y and z not in (x, y):
                via.setdefault((x, z), set()).add(y)
    assert len(via[one]) == 1 and len(via[two]) >= 2 and not lk(two) & lk(one)
    cross = None
    for x in sorted(p for p in people if job[p] == "pilot"):
        for y in sorted(p for p in people if job[p] == "baker"):
            hz = [z for (y2, z) in sorted(help_) if y2 == y and z != x]
            zs = [z for z in hz if (x, z) not in via]
            if zs and (x, y) not in mentor and not any((x, z) in (one, two) for z in hz):   # held pairs keep their paths
                cross = (x, y, zs[0])
                break
        if cross:
            break
    mentor.add((cross[0], cross[1]))
    via.setdefault((cross[0], cross[2]), set()).add(cross[1])
    held = {one, two, (cross[0], cross[2])}
    advise = {p for p in sorted(via) if job[p[0]] == "pilot" and rng.random() < 0.8} - held
    while len(advise) < len({p for p in via if job[p[0]] == "pilot"}) * 0.8 + 3:
        q = rng.choice(pairs)
        if q not in held:
            advise.add(q)
    facts = sorted([("mentor", a, b) for a, b in mentor] + [("help", a, b) for a, b in help_] + [("advise", a, b) for a, b in advise])
    return {"people": people, "job": job, "facts": facts, "one": one, "two": two, "cross": (cross[0], cross[2]), "via_cross": cross[1]}


def build(sc: dict, option: bool = True, skip_job=(), extra=()):
    gn = B.boot_grammar()
    lm = gn.core_modules["living_memory"]
    lm.path_conjectures = option
    lm.new_session()
    t0 = time.perf_counter()
    n = 0
    for p in sc["people"]:
        if p not in skip_job:
            lm.tell(f"{p.capitalize()} is a {sc['job'][p]}.")
            n += 1
    for s in extra:
        lm.tell(s)
        n += 1
    for v, a, b in sc["facts"]:
        lm.tell(B.sentence(v, a, b))
        n += 1
    return gn, lm, (time.perf_counter() - t0) / n


def q(pair) -> str:
    return B.question("advise", *pair)


def state(lm) -> str:
    return json.dumps({"items": [repr(i) for i in lm.lab.items], "src": lm.lab.src, "sources": lm.sources, "texts": lm.texts,
                       "journal": lm.journal}, default=str, sort_keys=True)


def short(rec: dict) -> dict:
    keep = ("claim", "status", "rule", "support", "counter", "condition", "bearers", "bearer", "per_bearer", "divergence", "conflicts")
    out = {k: rec[k] for k in keep if k in rec}
    out["paths"] = [{"via": p["via"], "links": p["links"], "admissible_under": p["admissible_under"], "cited": p["cited"],
                     "sentences": [[s["sentence"] for s in src] for src in p["sources"]]} for p in rec.get("paths", [])]
    return out


def main() -> None:
    sc = scenario()
    res, ok = {"scenario": {"held_out": {"one_path": sc["one"], "two_paths": sc["two"], "divergence": sc["cross"]},
                            "facts": len(sc["facts"])}}, {}
    gn, lm, t_on = build(sc, True)
    # T2 off by default
    gn_off, lm_off, t_off = build(sc, False)
    fresh = B.boot_grammar().core_modules["living_memory"]
    ok["T2_off_by_default"] = (fresh.path_conjectures is False and PM.path_conjecture(lm_off, q(sc["one"]), FAM) is None)
    # T1 output + T2 read only
    before = state(lm)
    t0 = time.perf_counter()
    recs = {k: PM.path_conjecture(lm, q(sc[k]), FAM) for k in ("one", "two", "cross")}
    t_pc = (time.perf_counter() - t0) / 3
    ok["T2_read_only"] = state(lm) == before
    r1, r2, r3 = recs["one"], recs["two"], recs["cross"]
    ok["T1_agree"] = (r2["status"] == "conjecture" and r2["bearer"] == "undetermined" and len(r2["bearers"]) == 2
                      and all(v["prediction"] == "yes" for v in r2["per_bearer"].values()) and r2["condition"]
                      and all(all(s for s in p["sources"]) for p in r2["paths"]))
    ok["T1_diverge"] = (r3["status"] == "abstain" and r3["bearer"] == "ambiguous" and "divergence" in r3
                        and len({v["prediction"] for v in r3["per_bearer"].values()}) == 2)
    obs = r3.get("divergence", {}).get("pair")
    ro = PM.path_conjecture(lm, q(obs), FAM) if obs else None
    ok["U2_divergence_kept"] = bool(ro) and {v["prediction"] for v in ro["per_bearer"].values()} == {"yes", "no"}
    # U3: the asked pair (carries the body, its link untold) is not a counter-example
    from grandnexus.memory.living import ATOM as _A
    links = [tuple(m.groups()[1:]) for m in (_A.match(it[1]) for it in lm.lab.items if it[0] == "fact")
             if m and not m.group(1) and m.group(2) not in ("is", "live")]
    body = tuple(r2["body"])
    s_all, c_all = PM.count([(PM.LinkIndex(links), PM.target_pairs(links, "advise"))], body)
    ok["U3_asked_pair_not_counted"] = (r2["support"] == s_all and r2["counter"] == c_all - 1)
    res["U3"] = {"support_counter_all_pairs": [s_all, c_all], "record": [r2["support"], r2["counter"]]}
    res["T1"] = {"agree": short(r2), "diverge": short(r3), "observation_pair": short(ro) if ro else None}
    # T3 families
    gn_d, lm_d, _ = build(sc, True)
    rd = PM.path_conjecture(lm_d, q(sc["two"]), FAM_DEFAULT)
    ok["T3_non_exclusive_default"] = rd["status"] != "abstain" and rd.get("condition") == [] and rd.get("bearers") == []
    y1 = sorted(r1["paths"])[0]["via"] if False else r1["paths"][0]["via"]
    gn_u, lm_u, _ = build(sc, True, skip_job=(y1,))
    ru = PM.path_conjecture(lm_u, q(sc["one"]), FAM)
    inter = [l for l in ru.get("per_bearer", {}) if l.startswith("intermediate")]
    ok["T3_context_unknown"] = bool(inter) and ru["per_bearer"][inter[0]]["reason"].startswith("context unknown") \
        and "excluded" not in ru["per_bearer"][inter[0]]["reason"]
    ok["U1_unknown_no_vote"] = (ru["status"] == "abstain" and ru["bearer"] == "context unknown" and "divergence" not in ru
                                and ru["per_bearer"][inter[0]]["prediction"] == "cannot say")
    other = "baker" if sc["job"][y1] == "pilot" else "pilot"
    gn_c, lm_c, _ = build(sc, True, extra=(f"{y1.capitalize()} is a {other}.",))
    rc = PM.path_conjecture(lm_c, q(sc["one"]), FAM)
    ok["T3_conflict"] = any(c["person"] == y1 and len(c["values"]) == 2 for c in rc["conflicts"]) and \
        rc["per_bearer"][inter[0]]["reason"].startswith("context unknown")
    ok["U1_conflict_no_vote"] = (rc["status"] == "abstain" and rc["bearer"] == "context unknown" and "divergence" not in rc
                                 and rc["per_bearer"][inter[0]]["prediction"] == "cannot say")
    res["T3"] = {"non_exclusive": {k: rd.get(k) for k in ("status", "rule", "condition", "bearers", "reason")},
                 "context_unknown": short(ru), "conflict": short(rc)}
    for g in (gn_off, gn_d, gn_u, gn_c):
        g.shutdown()
    # T4 retraction of the only justifying link (same instance, no reload)
    j0, strict0 = copy.deepcopy(lm.journal), lm.ask(q(sc["one"]))
    rec_before = PM.path_conjecture(lm, q(sc["one"]), FAM)
    link = rec_before["paths"][0]["links"][0]
    sent = B.sentence(*link)
    n_ret = lm.retract(sent)
    rec_after = PM.path_conjecture(lm, q(sc["one"]), FAM)
    j1 = lm.journal
    ok["T4"] = (rec_before["status"] == "conjecture" and n_ret == 1 and rec_after["status"] == "no path"
                and j1[:len(j0)] == j0 and len(j1) == len(j0) + 1 and j1[-1][0] == "retract"
                and strict0 == "unknown" and lm.ask(q(sc["one"])) == "unknown")
    res["T4"] = {"retracted": sent, "before": short(rec_before), "after": short(rec_after),
                 "journal": [len(j0), len(j1), j1[-1][:2]], "strict": [strict0, lm.ask(q(sc["one"]))]}
    # T5 retraction of one of two admissible paths
    j0, strict0 = copy.deepcopy(lm.journal), lm.ask(q(sc["two"]))
    rec_before = PM.path_conjecture(lm, q(sc["two"]), FAM)
    link = [p for p in rec_before["paths"] if p["cited"]][0]["links"][0]           # a link of a cited admissible path
    sent = B.sentence(*link)
    n_ret = lm.retract(sent)
    rec_after = PM.path_conjecture(lm, q(sc["two"]), FAM)
    j1 = lm.journal
    cited_sentences = [s["sentence"] for p in rec_after.get("paths", []) if p["cited"] for src in p["sources"] for s in src]
    ok["T5"] = (rec_before["status"] == "conjecture" and len([p for p in rec_before["paths"] if p["cited"]]) == 2 and n_ret == 1
                and rec_after["status"] == "conjecture" and len(rec_after["paths"]) == 1 and sent not in cited_sentences
                and j1[:len(j0)] == j0 and len(j1) == len(j0) + 1 and j1[-1][0] == "retract"
                and strict0 == "unknown" and lm.ask(q(sc["two"])) == "unknown")
    res["T5"] = {"retracted": sent, "before": short(rec_before), "after": short(rec_after),
                 "journal": [len(j0), len(j1), j1[-1][:2]], "strict": [strict0, lm.ask(q(sc["two"]))]}
    # T6 save / load, same configuration
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "mem.json"
        lm.save(path)
        gn2 = B.boot_grammar()
        lm2 = gn2.core_modules["living_memory"]
        lm2.path_conjectures = True
        lm2.load(path)
        same = all(json.dumps(PM.path_conjecture(lm, q(sc[k]), FAM), default=str, sort_keys=True)
                   == json.dumps(PM.path_conjecture(lm2, q(sc[k]), FAM), default=str, sort_keys=True) for k in ("one", "two", "cross"))
        gn2.shutdown()
    ok["T6_save_load"] = same
    res["T9_cost_ms"] = {"tell_off": round(t_off * 1000, 3), "tell_on": round(t_on * 1000, 3), "path_conjecture": round(t_pc * 1000, 2)}
    gn.shutdown()
    res["checks"] = ok
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    for k, v in ok.items():
        print(f"{k}: {'PASS' if v else 'FAIL'}")
    print("T9 cost (ms):", res["T9_cost_ms"])
    print("ALL OK" if all(ok.values()) else "FAIL")


if __name__ == "__main__":
    main()
