#!/usr/bin/env python
"""
Logbook 236-237: the living-memory premise-selection bench (Dot's frozen development bench), candidate side.
Offline, 0 API call (Python network disabled), no FOLIO, no seed consumed. Prints ids, counts and shas, never the text
of a case.

For every frozen case (96 pilot + 38 extension) and each reader it runs: the current route (option OFF), the candidate
(LivingMemory.premise_selection ON), and the same strict engine on every active premise; checks R1 (verdicts), R2
(returned citations: sufficient by an independent DPLL replay, provenance, hot retraction checks), R3 (counters and
latency) and the engine-unchanged guard of R4. The OFF route against the reference is checked by the frozen script
itself (`GrandNexus_Banc_Memoire.py baseline` on this tree, rows compared with Dot's JSON) and by tools/arch_compare.py.

  python -W ignore tools/memory_bench.py run [--out tests_lab/resultats/living/memory_bench_237.json]
  python -W ignore tools/memory_bench.py latency --case s5-cout-512     # one fresh process, first request (R3)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BENCH = ROOT / "tests_lab" / "memory_bench"
REFERENCE = "bc5b6ccdc748688727de07c5323a87193287318a"
DOT_BASELINE = BENCH / "GrandNexus_Memoire_Baseline_dot.json"
DOT_BASELINE_SHA = "1c3b47d8ff8d267ab7522ef1a34fce7f5cad61d9b654610ff1cf91a58808f91c"
LIMIT_FORWARDED, LIMIT_EXAMINED = 24, 128           # logbook 236 R3, volume series


def frozen():
    spec = importlib.util.spec_from_file_location("gn_banc_memoire", BENCH / "GrandNexus_Banc_Memoire.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def offline(*a, **k):
    raise RuntimeError("Network disabled by the bench")


def cases(b):
    assert sha(BENCH / b.ORIGINAL) == b.ORIGINAL_SHA, "pilot hash changed"
    assert sha(BENCH / b.EXTENSION) == b.EXTENSION_SHA, "extension hash changed"
    original = list(b.given(BENCH))
    ext = json.loads((BENCH / b.EXTENSION).read_text(encoding="utf-8"))
    assert ext == json.loads(json.dumps(list(b.render_supplement()))), "extension differs from its generator"
    assert len(original) == 96 and len(ext) == 38
    return original + ext


def rows_of(case):
    return [(op, a if op == "fact" else tuple(a), b) for op, a, b in case["rows"]]


def question_of(case):
    t = case["category"]
    return case.get("question", f"Is {case['person']} {'an' if t[0] in 'aeiou' else 'a'} {t}?")


# ------------------------------------------------------------------------------------------------ building memories
def grammar_memory(b, rows, selection, budget=None, skip=()):
    from grandnexus.cognition.living import LivingMemory
    lm = LivingMemory(reader="grammar")
    lm.premise_selection, lm.premise_budget = selection, budget
    for i, r in enumerate(rows):
        if i not in skip:
            assert lm.tell(b.english(r)) == 1
    return lm


def nx_memory(b, rows, english, selection, budget=None, skip=()):
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.nexus_logic import parse
    lm = LivingMemory(reader="translator", translator=SimpleNamespace(require_anchor=False))
    lm.premise_selection, lm.premise_budget = selection, budget
    lm.new_session()
    for i, r in enumerate(rows):
        if i in skip:
            continue
        sent, line = (b.english(r) if english else b.nx(r)), b.nx(r)
        p = parse(line)
        assert not p.rejections and len(p.facts) + len(p.rules) == 1
        lm._store_program(sent, line, p)
    return lm


def ask_nx(b, lm, case, detail=True):
    from grandnexus.nexus_logic import parse
    goal_line = "? " + b.noun(case["category"], case["person"].lower()) + "."
    t = time.perf_counter()
    ans, n, goal, lines = lm.mem.decide_goal(parse(goal_line), detail=True)
    strict = time.perf_counter() - t
    out = {"answer": ans, "goal": goal, "lines": lines, "strict_s": strict, "selection": lm.mem.last_selection}
    if detail:                                   # the detailed answer: the engine's used lines and their sources
        t = time.perf_counter()
        out["support_lines"] = lm._used_lines(lines, goal)[0] if goal else []
        out["support"], out["support_complete"] = lm._support_of_lines(lines, goal, ans) if goal else ([], True)
        out["support_s"] = time.perf_counter() - t
        out["missing_s"] = out["conjecture_s"] = 0.0            # not on the NX reader
        out["detail_s"] = strict + out["support_s"]
    return out


def ask_grammar(lm, q, detail=True):
    t = time.perf_counter()
    ans = lm.ask(q)
    strict = time.perf_counter() - t
    out = {"answer": ans, "strict_s": strict}
    if detail:
        t = time.perf_counter()
        d = lm.ask(q, detail=True)           # support, and missing() / conjecture() when unknown
        out.update(detail_s=time.perf_counter() - t, support=d["support"], support_complete=d["support_complete"],
                   selection=d.get("selection"), facts=d["facts"], goal=d["goal"],
                   support_items=d.get("support_items", []))
        t = time.perf_counter()
        lm._ask_grammar(q)                   # the support part alone (verdict + verdict_support + sources)
        out["support_s"] = time.perf_counter() - t
        out["missing_s"] = out["conjecture_s"] = 0.0
        if ans == "unknown":
            t = time.perf_counter()
            lm.missing(q)
            out["missing_s"] = time.perf_counter() - t
            t = time.perf_counter()
            lm.conjecture(q)
            out["conjecture_s"] = time.perf_counter() - t
    return out


# ------------------------------------------------------------------------------------------------ checks
def cited_rows(b, rows, a, english, lm):
    """Logbook 238 (C3): the exact premises the engine used -> row indices of the case, through their provenance
    (one journal entry each, re-read); failures and whether the cited sentences equal that provenance."""
    used = a.get("support_items", []) if lm.reader == "grammar" else a.get("support_lines", [])
    triples, bad = provenance(lm, used)
    sent_to_row = {}
    for i, r in enumerate(rows):
        sent_to_row.setdefault(b.english(r) if english else b.nx(r), i)
    idx = {sent_to_row[lm.journal[j][1]] for _s, j, _t in triples}
    cited = [(u["session"], u["journal"], u["sentence"]) for u in a["support"]]
    return idx, bad, len(cited) == len(set(cited)) and set(cited) == triples, used


def sufficient(b, rows, idx, case, ans) -> bool:
    if ans == "unknown":
        return True
    sub = [rows[i] for i in sorted(idx)]
    return bool(sub) and b.oracle(sub, case["person"], case["category"]) == ans


def full_engine(b, case, rows):
    """The strict engine on every active premise (the behaviour reference), both readers."""
    from grandnexus.memory.living import verdict_support
    from grandnexus.nexus_logic import decide, parse
    out = {}
    if case["grammar"]:
        lm = grammar_memory(b, rows, False)
        goal = f"is({case['person'].lower()},{case['category']})"
        out["grammar"] = verdict_support(list(lm.lab.items), goal)[0]
    lines = [b.nx(r) for r in rows] + ["? " + b.noun(case["category"], case["person"].lower()) + "."]
    out["nx"] = decide(parse("\n".join(lines)), use_knowledge=False).answer
    return out


def run_case(b, case):
    rows = rows_of(case)
    q, exp = question_of(case), case["expected"]
    full = full_engine(b, case, rows)
    rec = {"id": case["id"], "family": case["family"], "depth": case.get("depth"), "noise": case.get("noise"),
           "size": len(rows), "expected": exp, "full": full}
    readers = (["grammar"] if case["grammar"] else []) + ["nx"]
    for rd in readers:
        r = {}
        for on in (False, True):
            if rd == "grammar":
                lm = grammar_memory(b, rows, on)
                if on:
                    t = time.perf_counter()
                    lm.lab.premise_index()
                    r["index_build_s"] = time.perf_counter() - t
                    r["index_write"] = dict(lm.lab.pindex.write)
                a = ask_grammar(lm, q, detail=on)
            else:
                lm = nx_memory(b, rows, case["grammar"], on)
                if on:
                    t = time.perf_counter()
                    lm.mem.premise_index()
                    r["index_build_s"] = time.perf_counter() - t
                    r["index_write"] = dict(lm.mem.pindex.write)
                a = ask_nx(b, lm, case, detail=on)
            if not on:
                r["off"] = a["answer"]
                continue
            r["on"] = a["answer"]
            r["selection"] = a["selection"]
            for k in ("strict_s", "detail_s", "support_s", "missing_s", "conjecture_s"):
                r[k] = a[k]
            idx, bad, same, used = cited_rows(b, rows, a, case["grammar"], lm)
            r["cited"] = len(idx)
            r["provenance_bad"] = [list(map(str, x)) for x in bad]
            r["cited_equals_provenance"] = same
            r["sufficient"] = sufficient(b, rows, idx, case, a["answer"]) and len(idx) == len(used)
            r["replay"] = check_answer(lm, {"goal": a["goal"], "answer": a["answer"], "support": a["support"],
                                            "support_items": used, "support_lines": used})["pass"]
            r["support_complete"] = a["support_complete"]
        rec[rd] = r
    return rec


def hot_checks(b, allcases):
    """R2 hot checks: preuve_alternative (retract on the same instance, then save / load: still yes, cited only by the
    remaining sources) and contra_longue (its only path cut: unknown)."""
    out = []
    for case in allcases:
        if case["family"] not in ("preuve_alternative", "contra_longue") or not case["id"].endswith("intact"):
            continue
        rows = rows_of(case)
        target = {"preuve_alternative": "yes", "contra_longue": "unknown"}[case["family"]]
        removed = tuple(case["remove"]) if case["remove"][0] == "fact" else ("rule", tuple(case["remove"][1]), case["remove"][2])
        ri = rows.index(removed)
        q = question_of(case)
        for rd in ("grammar", "nx"):
            with tempfile.TemporaryDirectory() as tmp:
                path = pathlib.Path(tmp) / "mem.json"
                if rd == "grammar":
                    lm = grammar_memory(b, rows, True)
                    before = lm.ask(q)
                    t = time.perf_counter()
                    n = lm.retract(b.english(rows[ri]))
                    retract_s = time.perf_counter() - t
                    x1 = ask_grammar(lm, q)
                    lm.save(path)
                    lm2 = grammar_memory(b, [], True)
                    lm2.load(path)
                    x2 = ask_grammar(lm2, q)
                    ans1, ans2 = x1["answer"], x2["answer"]
                else:                        # NX has no retract (logbook 149): rebuild without the removed line
                    lm0 = nx_memory(b, rows, case["grammar"], True)
                    before = ask_nx(b, lm0, case)["answer"]
                    t = time.perf_counter()
                    lm = nx_memory(b, rows, case["grammar"], True, skip={ri})
                    retract_s, n = time.perf_counter() - t, 1
                    x1 = ask_nx(b, lm, case)
                    lm.save(path)
                    lm2 = nx_memory(b, [], case["grammar"], True)
                    lm2.load(path)
                    x2 = ask_nx(b, lm2, case)
                    ans1, ans2 = x1["answer"], x2["answer"]
                c1, bad1, same1, _u1 = cited_rows(b, rows, x1, case["grammar"], lm)
                c2, bad2, same2, _u2 = cited_rows(b, rows, x2, case["grammar"], lm2)
                ok = (n == 1 and ans1 == target and ans2 == target and ri not in c1 | c2 and not bad1 + bad2
                      and same1 and same2
                      and sufficient(b, rows, c1, case, ans1) and sufficient(b, rows, c2, case, ans2))
                out.append({"id": case["id"], "reader": rd, "before": before, "after": ans1, "after_reload": ans2,
                            "target": target, "removed_cited": ri in c1 | c2, "retract_s": round(retract_s, 4),
                            "pass": ok})
    return out


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))] if xs else None


def summary(recs, hot):
    S = {}
    for rd in ("grammar", "nx"):
        rs = [r for r in recs if rd in r]
        r1 = [r["id"] for r in rs if r[rd]["on"] != r["full"][rd]]
        wrong = [r["id"] for r in rs if r[rd]["on"] in ("yes", "no") and r[rd]["on"] != r["expected"]]
        masked = [r["id"] for r in rs if r["expected"] == "contradictory" and r[rd]["on"] != "contradictory"]
        insuff = [r["id"] for r in rs if not r[rd]["sufficient"]]
        prov = [r["id"] for r in rs if r[rd]["provenance_bad"] or not r[rd]["cited_equals_provenance"]]
        replay_fail = [r["id"] for r in rs if not r[rd]["replay"]]
        c2 = [r["id"] for r in rs if r[rd]["selection"] and not (r[rd]["selection"]["forwarded"] <= r[rd]["selection"]["examined"]
                                                               <= r[rd]["selection"]["visits"])]
        twins = {}
        for r in rs:
            if r["id"].endswith(("-cut", "-intact")):
                twins.setdefault(r["id"].rsplit("-", 1)[0], {})[r["id"].rsplit("-", 1)[1]] = r[rd]["on"]
        flagged = [r["id"] for r in rs if r["size"] >= 36 and r[rd]["selection"]
                   and r[rd]["selection"]["forwarded"] >= 0.8 * r[rd]["selection"]["corpus"]]
        routes = {}
        for r in rs:
            k = (r[rd]["selection"] or {}).get("route", "legacy")
            routes[k] = routes.get(k, 0) + 1
        vol = {r["id"]: {k: r[rd]["selection"][k] for k in ("corpus", "forwarded", "examined", "visits", "index_accesses",
                                                             "witness", "route")}
               for r in rs if r["family"] == "cout"}
        vol_ok = all(v["forwarded"] <= LIMIT_FORWARDED for v in vol.values()) and \
            all(v["examined"] <= LIMIT_EXAMINED for k, v in vol.items() if k.endswith("-512"))
        by = {}
        for r in rs:
            key = f"depth {r['depth']}" if r["depth"] else (f"noise {r['noise']}" if r["family"] == "cout" else "signed pairs")
            by.setdefault(key, []).append(r)
        cost = {}
        for key, grp in sorted(by.items()):
            c = {}
            for f in ("forwarded", "examined", "visits", "index_accesses"):
                xs = [g[rd]["selection"][f] for g in grp]
                c[f] = {"p50": pct(xs, .5), "p95": pct(xs, .95), "max": max(xs)}
            for f in ("strict_s", "support_s", "missing_s", "conjecture_s", "detail_s"):
                xs = [g[rd][f] for g in grp]
                c[f] = {"p50": round(pct(xs, .5), 5), "p95": round(pct(xs, .95), 5), "max": round(max(xs), 5)}
            c["corpus"] = sorted({g["size"] for g in grp})
            c["n"] = len(grp)
            cost[key] = c
        S[rd] = {"n": len(rs), "R1_equal_full": len(rs) - len(r1), "R1_mismatch": r1,
                 "candidate_vs_key": sum(r[rd]["on"] == r["expected"] for r in rs),
                 "off_vs_key": sum(r[rd]["off"] == r["expected"] for r in rs),
                 "wrong_yes_no": wrong, "masked_contradiction": masked, "insufficient_citations": insuff,
                 "bad_provenance": prov, "replay_fail": replay_fail, "C2_count_violations": c2, "twins_all_unknown": [k for k, v in twins.items() if set(v.values()) == {"unknown"}
                                                                and any(c["expected"] != "unknown" for c in rs if c["id"].startswith(k))],
                 "flag_80pct": flagged, "routes": routes, "volume": vol, "R3_volume_pass": vol_ok, "cost": cost,
                 "index_build_s_max": round(max(r[rd]["index_build_s"] for r in rs), 4),
                 "write_engine_checks_max": max(r[rd]["index_write"]["engine_checks"] for r in rs)}
    S["hot"] = {"pass": all(h["pass"] for h in hot), "n": len(hot), "rows": hot}
    return S


def journal_session(lm, j: int) -> int:
    """Logbook 240 (P1): the session of journal position j, re-counted from the journal's own 'session' entries."""
    return sum(1 for e in lm.journal[:j] if e[0] == "session") - 1


def provenance(lm, used: list) -> tuple:
    """Logbook 238-240 (C3): the exact premises the engine used -> (expected citation triples (session, journal,
    sentence), failures). Each premise is traced through the memory's own record (lab.src on the grammar reader,
    Memory.explain on NX) to one journal entry, which is re-read: a told text, not retracted, whose own reading really
    holds that premise (grammar universal rules WITH their polarity, P2; partial retractions honoured on NX). The
    session is re-counted from the journal and the sentence is the told text (or its anchored quote, which must occur
    in it). A premise of the same entry that the engine did not use is never added."""
    from grandnexus.memory.living import _line_key
    from grandnexus.nexus_logic import parse
    from grandnexus.cognition.living import _stmt
    retracted, partial = lm.retracted(), lm.retracted_statements()
    triples, bad = set(), []
    for p in used:
        if lm.reader == "grammar":
            src = lm.lab.src[p]
            srcs = [src] if src is not None else []
        else:
            srcs = lm.mem.explain(p)
        if not srcs:
            bad.append((p, "no source"))
            continue
        for sid, quote in srcs:
            j = lm.sources[sid]["journal"]
            e = lm.journal[j] if j < len(lm.journal) else None
            if e is None or j in retracted or e[0] != ("tell" if lm.reader == "grammar" else "program"):
                bad.append((p, f"journal {j} not a live telling"))
                continue
            if lm.reader == "grammar":
                ex = lm.extractor.extract(e[1])
                held = [("fact", x) for x in ex.facts] + [("univ", u["category"], u["clause"].obj, bool(u["clause"].negated))
                                                          for u in ex.universals]
                it = lm.lab.items[p]
                ok = (it if it[0] == "fact" else (*it[:3], bool(it[3].negated))) in held
            else:
                gone = set(partial.get(j, []))
                prog = parse("\n".join(l for l in e[2].splitlines() if _stmt(l) not in gone), source_text=e[1],
                             require_anchor=False)
                held = {_line_key(str(l)) for l, _s, k in prog.facts if not k} | {_line_key(str(r)) for r in prog.rules if not r.knowledge}
                if lm.mem.names:                   # logbook 176: constants as stored
                    rn = lm.mem._renaming(prog)
                    if rn:
                        from grandnexus.memory.living import _rename
                        from dataclasses import replace
                        held |= {_line_key(str(_rename(l, rn))) for l, _s, k in prog.facts if not k}
                        held |= {_line_key(str(replace(r, body=tuple(_rename(x, rn) for x in r.body), head=_rename(r.head, rn))))
                                 for r in prog.rules if not r.knowledge}
                ok = _line_key(p) in held
            if quote and quote not in e[1]:
                bad.append((p, f"journal {j}: quote not in the told text"))
            elif not ok:
                bad.append((p, f"journal {j} does not hold it"))
            else:
                triples.add((journal_session(lm, j), j, quote if quote else e[1]))
    return triples, bad


def check_answer(lm, d: dict) -> dict:
    """R4 option on (used by tools/arch_compare.py --premise-selection): a closed answer that went through the
    selection, checked against the strict engine on every active premise; logbook 238-240 (C3): the exact premises the
    engine used (support_items / support_lines), their provenance, each citation equal to one triple (session,
    journal position, sentence) derived from the journal (no extra, no missing, no duplicate), and the verdict replayed
    on those premises alone."""
    from grandnexus.memory.living import verdict
    from grandnexus.nexus_logic import decide, parse
    goal, ans = d["goal"], d["answer"]
    cited = [(u["session"], u["journal"], u["sentence"]) for u in d.get("support", [])]
    if lm.reader == "grammar":
        used = list(d.get("support_items", []))
        full = verdict(list(lm.lab.items), goal)
        replay = verdict([lm.lab.items[i] for i in used], goal) if used else "unknown"
    else:
        used = list(d.get("support_lines", []))
        lines = [l for l, _x in lm.mem.statements]
        full = decide(parse("\n".join(lines + [f"? {goal}."]), require_anchor=False), use_knowledge=False).answer
        replay = decide(parse("\n".join(used + [f"? {goal}."]), require_anchor=False),
                        use_knowledge=False).answer if used else "unknown"
    triples, bad = provenance(lm, used)
    exact = len(cited) == len(set(cited)) and set(cited) == triples
    ok = full == ans and (ans == "unknown" or replay == ans) and not bad and exact and (ans != "unknown" or not used)
    return {"goal": goal, "answer": ans, "full": full, "replay": replay, "used": len(used), "provenance_bad": bad,
            "cited_equals_provenance": exact, "pass": ok}


def engine_guard() -> dict:
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    diff = subprocess.run(["git", "diff", "--stat", REFERENCE, "--", "grandnexus/nexus_logic"], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "grandnexus"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip()
    return {"executed_commit": head, "reference": REFERENCE, "engine_diff_vs_reference": diff or "none",
            "grandnexus_uncommitted": dirty or "none"}


def latency(case_id: str) -> dict:
    """One fresh process: build the memory, build the index (timed apart), then the FIRST request (strict, then
    detailed on a second memory built the same way)."""
    b = frozen()
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = offline
    case = next(c for c in cases(b) if c["id"] == case_id)
    rows, q = rows_of(case), question_of(case)
    out = {"id": case_id}
    for rd in (["grammar"] if case["grammar"] else []) + ["nx"]:
        res = {}
        for detail in (False, True):
            t = time.perf_counter()
            lm = grammar_memory(b, rows, True) if rd == "grammar" else nx_memory(b, rows, case["grammar"], True)
            res["tell_s"] = round(time.perf_counter() - t, 4)
            t = time.perf_counter()
            (lm.lab if rd == "grammar" else lm.mem).premise_index()
            res["index_build_s"] = round(time.perf_counter() - t, 4)
            t = time.perf_counter()
            if rd == "grammar":
                lm.ask(q, detail=detail)
            else:
                a = ask_nx(b, lm, case, detail=detail)
            res["detail_s" if detail else "strict_s"] = round(time.perf_counter() - t, 5)
        out[rd] = res
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", default=str(ROOT / "tests_lab" / "resultats" / "living" / "memory_bench_240.json"))
    l = sub.add_parser("latency")
    l.add_argument("--case", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "latency":
        print(json.dumps(latency(a.case)))
        return 0
    guard = engine_guard()
    print(json.dumps(guard, indent=1))
    b = frozen()
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = offline
    allc = cases(b)
    assert sha(DOT_BASELINE) == DOT_BASELINE_SHA
    t = time.perf_counter()
    recs = [run_case(b, c) for c in allc]
    hot = hot_checks(b, allc)
    fresh = []
    for c in allc:
        if c["family"] == "cout":
            p = subprocess.run([sys.executable, "-W", "ignore", __file__, "latency", "--case", c["id"]],
                               capture_output=True, text=True, cwd=ROOT)
            fresh.append(json.loads(p.stdout.strip().splitlines()[-1]))
    S = summary(recs, hot)
    S["fresh_process_volume"] = fresh
    S["seconds"] = round(time.perf_counter() - t, 1)
    for rd in ("grammar", "nx"):
        s = S[rd]
        print(f"{rd}: n={s['n']} R1 equal to full engine {s['R1_equal_full']}/{s['n']} "
              f"(candidate vs key {s['candidate_vs_key']}, OFF vs key {s['off_vs_key']}); wrong yes/no {len(s['wrong_yes_no'])}, "
              f"masked contradictions {len(s['masked_contradiction'])}, insufficient citations {len(s['insufficient_citations'])}, "
              f"bad provenance {len(s['bad_provenance'])}, replay fail {len(s['replay_fail'])}, "
              f"C2 count violations {len(s['C2_count_violations'])}, twins all unknown {len(s['twins_all_unknown'])}; routes {s['routes']}; "
              f">=80% flags {len(s['flag_80pct'])}; R3 volume {'PASS' if s['R3_volume_pass'] else 'FAIL'}")
        for k, v in s["volume"].items():
            print(f"   {k}: corpus {v['corpus']} forwarded {v['forwarded']} examined {v['examined']} visits {v['visits']} "
                  f"index accesses {v['index_accesses']} witness {v['witness']} route {v['route']}")
    print(f"hot checks: {'PASS' if S['hot']['pass'] else 'FAIL'} ({S['hot']['n']})")
    for f in fresh:
        print("   fresh process", json.dumps(f))
    payload = {"logbook": 240, "guard": guard, "summary": S, "rows": recs}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{out} sha256 {sha(out)[:16]}  ({S['seconds']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
