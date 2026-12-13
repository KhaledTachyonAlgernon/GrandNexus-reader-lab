#!/usr/bin/env python
"""
Bearers the learning observations cannot separate (logbook 213, sandbox). Offline, 0 API call, development seeds 5 and
11 only. Per seed 12 situations: 4 confounded with a hidden source bearer, 4 confounded with a hidden intermediate
bearer (in the 10 dev worlds the body's first link only joins people with the same value of the attribute, so source
and intermediate explain exactly the same observations), 2 source-borne + 2 intermediate-borne n°207 controls.
Learner: n°208's bearer_learn (body + table, unchanged), then path_mining.bearer_candidates / bearer_decide_all.
Criteria D1-D7 in logbook 213.

  python -W ignore tools/path_confound.py --seed 5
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

from living_bench import DEBUG_SEEDS, NAMES                                                    # noqa: E402
import path_mining as B                                                                         # noqa: E402
import path_bearer as PB                                                                        # noqa: E402
from grandnexus.memory import path_mining as PM                                                # noqa: E402

TYPES = ["conf_source"] * 4 + ["conf_intermediate"] * 4 + ["source"] * 2 + ["intermediate"] * 2
N_DEV, N_HELD = 10, 10
RESULTS_DIR = ROOT / "tests_lab" / "resultats" / "path_mining"
FWD_ROLES, REV_ROLES = ("x", "y", "z"), ("z", "y", "x")


def situations(seed: int) -> list:
    rng = random.Random(seed * 7919 + 213)
    out, seen = [], set()
    for typ in TYPES:
        while True:
            t, r1, r2, r3 = rng.sample(B.VERBS, 4)
            d1, d2 = rng.choice((PM.FWD, PM.INV)), rng.choice((PM.FWD, PM.INV))
            if (t, r1, d1, r2, d2) not in seen:
                seen.add((t, r1, d1, r2, d2))
                break
        attr = rng.choice(sorted(PB.ATTRS))
        value = rng.choice(PB.ATTRS[attr])
        out.append({"type": typ, "target": t, "r1": r1, "d1": d1, "r2": r2, "d2": d2, "decoy": r3, "attr": attr, "value": value})
    return out


def hidden(sit: dict) -> dict:
    """The n°207 situation that generates the target: the hidden true bearer."""
    return dict(sit, type="source" if sit["type"] in ("conf_source", "source") else "intermediate")


def make_world(sit: dict, wseed: int, confound: bool) -> dict:
    """n°207's make_world; with confound, a copy of it where r1 only joins people sharing the attribute value."""
    h = hidden(sit)
    if not confound:
        return PB.make_world(h, wseed)
    rng = random.Random(wseed)
    people = [n.lower() for n in rng.sample(NAMES, B.N_PEOPLE)]
    order = people[:]
    rng.shuffle(order)
    attrs = {p: {"A": PB.ATTRS["A"][i % 2], "B": PB.ATTRS["B"][(i // 2) % 2]} for i, p in enumerate(order)}
    pairs = [(a, b) for a in people for b in people if a != b]
    same = [(a, b) for a, b in pairs if attrs[a][sit["attr"]] == attrs[b][sit["attr"]]]
    links = {}
    for v in B.VERBS:
        if v in (sit["target"], sit["decoy"]):
            continue
        links[v] = set(rng.sample(same if v == sit["r1"] else pairs, B.N_LINKS))
    decoy = set(rng.sample(sorted(links[sit["r2"]]), B.N_LINKS // 2))
    while len(decoy) < B.N_LINKS:
        decoy.add(rng.choice(pairs))
    links[sit["decoy"]] = decoy
    idx = PM.LinkIndex([(v, a, b) for v, s in links.items() for a, b in s])
    via = PM.body_pairs_via(idx, (sit["r1"], sit["d1"], sit["r2"], sit["d2"]))
    ok = lambda p: attrs[p][sit["attr"]] == sit["value"]                                   # noqa: E731
    target = set()
    for x in sorted(people):
        kept = [(a, z) for a, z in sorted(via) if a == x and rng.random() < B.P_RULE]
        if h["type"] == "source":
            true = [p for p in kept if ok(x)]
        else:
            true = [p for p in kept if any(ok(y) for y in via[p])]
        target |= set(true)
        others = [z for z in sorted(people) if z != x and (x, z) not in target]
        target |= {(x, z) for z in rng.sample(others, len(kept) - len(true))}
    base = len(target)
    while len(target) < base + round(B.NOISE * base):
        target.add(rng.choice(pairs))
    links[sit["target"]] = target
    return {"people": people, "attrs": attrs, "facts": sorted((v, a, b) for v, s in links.items() for a, b in s),
            "target": target, "via": via}


def run_situation(seed: int, si: int, sit: dict) -> dict:
    tgt, conf = sit["target"], sit["type"].startswith("conf")
    dev = [make_world(sit, seed * 100000 + si * 1000 + w + 5500, conf) for w in range(N_DEV)]
    held = [make_world(sit, seed * 100000 + si * 1000 + w + 5700, False) for w in range(N_HELD)]
    mem, attrs_list, mismatch, dev_check = [], [], 0, {"pairs": 0, "differ": 0}
    for w in dev:
        gn = PB.tell(w, tgt, mask=False)
        facts = B.told_facts(gn, w["people"])
        at = PB.told_attrs(gn, w["people"])
        gn.shutdown()
        mismatch += len(set(facts) ^ set(w["facts"])) + sum(at.get(p) != a for p, a in w["attrs"].items())
        mem.append((PM.LinkIndex(facts), PM.target_pairs(facts, tgt)))
        attrs_list.append(at)
        for (x, z), ys in w["via"].items():                        # confounding check: does any intermediate differ from x?
            dev_check["pairs"] += 1
            dev_check["differ"] += any(at[y][sit["attr"]] != at[x][sit["attr"]] for y in ys)
    rule = PM.bearer_learn(mem, attrs_list, tgt, roles=FWD_ROLES)
    rule_rev = PM.bearer_learn(mem, attrs_list, tgt, roles=REV_ROLES)
    cands = PM.bearer_candidates(rule)
    cands_rev = PM.bearer_candidates(rule_rev)
    single = (rule["role"], rule.get("attr")) if rule and rule["role"] else None
    single_rev = (rule_rev["role"], rule_rev.get("attr")) if rule_rev and rule_rev["role"] else None
    counts = {"agree_conj": 0, "agree_conj_right": 0, "agree_abstain": 0, "agree_abstain_gold": 0, "diverge": 0,
              "diverge_abstained": 0, "diverge_obs_ok": 0, "diverge_gold": 0, "single_right": 0, "single_wrong": 0,
              "undetermined_label_ok": 0, "cite_ok": 0, "order_same": True, "control_same_as_208": True}
    j9 = {"checked": 0, "bad": 0}
    traces = {}
    for wi, w in enumerate(held):
        gn = PB.tell(w, tgt, mask=True)
        facts = B.told_facts(gn, w["people"])
        at = PB.told_attrs(gn, w["people"])
        idx = PM.LinkIndex(facts)
        gold = set(w["target"])
        dec = PM.bearer_decide_all(idx, at, rule, cands)
        dec_rev = PM.bearer_decide_all(idx, at, rule_rev, list(reversed(cands_rev)))
        canon = lambda D: sorted((p, json.dumps(d, sort_keys=True, default=str)) for p, d in D.items())   # noqa: E731
        if canon(dec) != canon(dec_rev):
            counts["order_same"] = False
        d208 = PM.bearer_decide(idx, at, rule)                    # n°208: the first candidate only
        if not conf:
            if {p: (d["conjecture"], d["cite"], d["reason"]) for p, d in d208.items()} != \
               {p: (d["conjecture"], d["cite"], d["reason"]) for p, d in dec.items()}:
                counts["control_same_as_208"] = False
        else:
            for p, d in dec.items():
                labels = sorted(d["per_bearer"])
                if d["bearer"] == "ambiguous":
                    counts["diverge"] += 1
                    counts["diverge_gold"] += p in gold
                    counts["diverge_abstained"] += not d["conjecture"]
                    q = d["observation"]["pair"]
                    counts["diverge_obs_ok"] += len({dec[q]["per_bearer"][l]["conjecture"] for l in labels}) > 1
                    if d208[p]["conjecture"]:                     # n°208 conjectures; abstentions are not scored
                        counts["single_right" if p in gold else "single_wrong"] += 1
                    if wi == 0 and "diverge" not in traces:
                        traces["diverge"] = {"world": wi, "pair": p, "decision": d, "gold_after": p in gold,
                                             "n208_single": d208[p]}
                elif d["conjecture"]:
                    counts["agree_conj"] += 1
                    counts["agree_conj_right"] += p in gold
                    counts["undetermined_label_ok"] += d["bearer"] == "undetermined"
                    adm = [y for y in d["cite"] if at[y][sit["attr"]] == sit["value"]]
                    counts["cite_ok"] += bool(d["cite"]) and len(adm) == len(d["cite"])
                    if "agree" not in traces:
                        traces["agree"] = {"world": wi, "pair": p, "decision": d, "gold_after": p in gold}
                else:
                    counts["agree_abstain"] += 1
                    counts["agree_abstain_gold"] += p in gold
        probe = sorted(gold | {p for p, d in dec.items() if d["conjecture"]})
        sample = random.Random(seed * 100000 + si * 1000 + wi + 5950).sample(sorted(facts), 30)
        before = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        after = [gn.ask(B.question(tgt, a, b)) for a, b in probe] + [gn.ask(B.question(*f)) for f in sample]
        n = len(probe)
        j9["checked"] += len(before)
        j9["bad"] += sum(x != "unknown" for x in before[:n] + after[:n]) + sum(x != "yes" for x in before[n:] + after[n:])
        gn.shutdown()
    truth_role = "x" if hidden(sit)["type"] == "source" else "y"
    want = ({("x", sit["attr"], sit["value"]), ("y", sit["attr"], sit["value"])} if conf
            else {(truth_role, sit["attr"], sit["value"])})
    got = {(c["role"], c["attr"], c["admitted"]) for c in cands}
    return {"situation": si, "type": sit["type"], "sit": sit, "rule": PB.describe_rule(rule), "reader_mismatch_dev": mismatch,
            "dev_confounding": dev_check, "candidates": cands, "candidates_reverse": cands_rev,
            "D1": got == want, "single_208": single, "single_208_reversed": single_rev,
            "counts": counts, "j9": j9, "traces": traces}


def verdict(res: list) -> dict:
    conf = [s for s in res if s["type"].startswith("conf")]
    ctrl = [s for s in res if not s["type"].startswith("conf")]
    tot = {k: sum(s["counts"][k] for s in conf) for k in conf[0]["counts"] if not isinstance(conf[0]["counts"][k], bool)}
    v = {"totals_confounded": tot}
    v["D1"] = {"confounded_ok": sum(s["D1"] for s in conf), "of": len(conf), "controls_ok": sum(s["D1"] for s in ctrl),
               "of_controls": len(ctrl)}
    v["D1"]["pass"] = v["D1"]["confounded_ok"] == len(conf) and v["D1"]["controls_ok"] == len(ctrl)
    flips = sum(s["single_208"] != s["single_208_reversed"] for s in conf)
    v["D2"] = {"order_same": sum(s["counts"]["order_same"] for s in res), "of": len(res), "dumb_208_flips": flips}
    v["D2"]["pass"] = v["D2"]["order_same"] == len(res) and flips >= 6
    prec = tot["agree_conj_right"] / tot["agree_conj"] if tot["agree_conj"] else 0.0
    v["D3"] = {"conjectures": tot["agree_conj"], "right": tot["agree_conj_right"], "precision": round(prec, 3),
               "labelled_undetermined": tot["undetermined_label_ok"], "citations_admissible": tot["cite_ok"],
               "agreeing_abstentions": tot["agree_abstain"], "of_which_target_true": tot["agree_abstain_gold"]}
    v["D3"]["pass"] = (prec >= 0.6 and tot["undetermined_label_ok"] == tot["agree_conj"] and tot["cite_ok"] == tot["agree_conj"])
    v["D4"] = {"diverging": tot["diverge"], "abstained": tot["diverge_abstained"], "observation_discriminates": tot["diverge_obs_ok"],
               "target_true_among_them": tot["diverge_gold"], "n208_single_right": tot["single_right"], "n208_single_wrong": tot["single_wrong"]}
    v["D4"]["pass"] = tot["diverge"] > 0 and tot["diverge_abstained"] == tot["diverge"] and tot["diverge_obs_ok"] == tot["diverge"]
    v["D4b"] = {"pass": tot["single_wrong"] >= 1}
    v["D5"] = {"same_as_208": sum(s["counts"]["control_same_as_208"] for s in ctrl), "of": len(ctrl)}
    v["D5"]["pass"] = v["D5"]["same_as_208"] == len(ctrl)
    v["D6"] = {"checked": sum(s["j9"]["checked"] for s in res), "bad": sum(s["j9"]["bad"] for s in res)}
    v["D6"]["pass"] = v["D6"]["bad"] == 0
    v["continue"] = all(v[k]["pass"] for k in ("D1", "D2", "D3", "D4", "D4b", "D5", "D6"))
    return v


def run(seed: int) -> dict:
    t0 = time.time()
    res = []
    for si, sit in enumerate(situations(seed)):
        res.append(run_situation(seed, si, sit))
        print(f"  situation {si + 1}/{len(TYPES)} ({sit['type']}) {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    out = {"seed": seed, "verdict": verdict(res), "situations": res, "seconds": round(time.time() - t0, 1)}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"path_confound_seed{seed}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    a = ap.parse_args()
    if a.seed not in DEBUG_SEEDS:
        sys.exit(f"sandbox: development seeds {DEBUG_SEEDS} only (67 reserved, 89 free)")
    r = run(a.seed)
    v = r["verdict"]
    for k in ("D1", "D2", "D3", "D4", "D4b", "D5", "D6"):
        print(f"{k} {'PASS' if v[k]['pass'] else 'FAIL'}  {v[k]}")
    print(f"continue: {v['continue']}; reader mismatch {sum(s['reader_mismatch_dev'] for s in r['situations'])}; "
          f"dev pairs with a differing intermediate (confounded) {sum(s['dev_confounding']['differ'] for s in r['situations'] if s['type'].startswith('conf'))}; {r['seconds']} s")


if __name__ == "__main__":
    main()
