#!/usr/bin/env python
"""
Version comparison of the living memory (logbook 197): two code versions get exactly the same inputs and the bench
compares, after EVERY observation, what each version answers, cites, stores, asks and conjectures. Offline, 0 API call,
debug seeds 5 and 11 and archived development readings only. Prints path names, steps, fields and shas, never the text
of a generated or archived item (paths E and F are hand-written in this file).

Recorded per observation: strict answer (unknown = abstention), number of statements retrieved, citations (session,
journal position, sentence sha), support_complete, elements of open answers with their citations, the memory state
(items and sources; residence events with their superseded / derived flags), missing-statement requests, conjecture,
hypotheses with revised / because_of (retirement reasons), active question chosen and next_if.
Paths:
  A  world v2 (tracks L, Q), seeds 5 and 11, 3 worlds x 12 sessions, yes/no and open questions, after each sentence
  B  multi-role noisy change (n°190-196), seeds 5 and 11, 3 worlds, 10% and 25% exceptions, revision off / on
  C  active question, world v3 (n°159-163), seeds 5 and 11, 3 worlds, adaptive policy, revision off / on
  D  archived LLM readings of development, replayed without a call: reader_holdout seed 5 (n°181, both systems) and
     reader_repair's rerun of the n°175 stories (seen since n°176, both systems)
  E  the six intended differences between readers (logbook 197), one hand-written case each, both readers
  F  hand-written chains of 2 to 5 links, both polarities, both readers (LLM with repair 1 and repair 0)

  python -W ignore tools/arch_compare.py run --ref 61b5e2d                    # R2: reference vs working tree
  python -W ignore tools/arch_compare.py run --ref 61b5e2d --grammar-reach    # R3, option on
  python -W ignore tools/arch_compare.py run --ref 61b5e2d --candidate REF    # R0: reference vs itself
  python -W ignore tools/arch_compare.py selftest --ref 61b5e2d               # R1: six mutants must be flagged
  python -W ignore tools/arch_compare.py run --ref bc5b6cc --premise-selection   # logbook 237, option on
  python -W ignore tools/arch_compare.py chain4                               # R3: the 4-link chain, option off / on
  python -W ignore tools/arch_compare.py trace --code <root> --out <file.json> [--grammar-reach]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "tests_lab" / "resultats" / "living"
SEEDS = (5, 11)
WORLDS = 3


def H(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------------------------------------------ hand-written cases
# E: the six intended differences (logbook 197). Each case: tellings (text, LLM program, session) and questions.
def _p(fact: str, quote: str) -> str:
    return f'{fact} @ "{quote}"'


E_CASES = {
    "E1_one_city": {"tell": [("Ann lives in Lyon.", [_p("lives_in(ann, lyon).", "Ann lives in Lyon")], 0)],
                    "ask": ["Does Ann live in Lyon?", "Does Ann live in Oslo?"]},
    "E2_open_kinds": {"tell": [("Bob is a pilot.", [_p("pilot(bob).", "Bob is a pilot")], 0),
                               ("Bob lives in Rome.", [_p("lives_in(bob, rome).", "Bob lives in Rome")], 0),
                               ("Bob lives in Nice.", [_p("lives_in(bob, nice).", "Bob lives in Nice")], 1)],
                      "ask": ["Where does Bob live?", "Where did Bob live before?", "Who lives in Nice?", "What is Bob?",
                              "Who is a pilot?"]},
    "E3_former_names": {"tell": [("Tariq Aziz used to live in Porto. He lives in Lyon.",
                                  [_p("lived_in(tariq_aziz, porto).", "Tariq Aziz used to live in Porto") + "\n"
                                   + _p("lives_in(tariq_aziz, lyon).", "He lives in Lyon")], 0)],
                        "ask": ["Where did Tariq live before?", "Where does Tariq live?", "Does Tariq live in Porto?"]},
    "E4_hypotheses": {"tell": [(f"{n} is a baker.", [_p(f"baker({n.lower()}).", f"{n} is a baker")], 0) for n in
                               ("Ann", "Bob", "Cid", "Dan", "Eve", "Fay")]
                              + [(f"{n} is calm.", [_p(f"calm({n.lower()}).", f"{n} is calm")], 0) for n in
                                 ("Ann", "Bob", "Cid", "Dan", "Eve", "Fay")]
                              + [("Gus is a baker.", [_p("baker(gus).", "Gus is a baker")], 0)],
                      "ask": ["Is Gus calm?", "Is Gus a pilot?"], "retract": "Fay is calm."},
    "E5_lemma": {"tell": [("James is a pilot.", [_p("pilot(james).", "James is a pilot")], 0),
                          ("Every pilot is a traveler.", [_p("pilot(V) => traveler(V).", "Every pilot is a traveler")], 0)],
                 "ask": ["Is James a pilot?", "Is James a traveler?", "What is James?"]},
    "E6_correction": {"tell": [("Ann lives in Lyon.", [_p("lives_in(ann, lyon).", "Ann lives in Lyon")], 0),
                               ("Ann never lived in Lyon.", [_p("not lives_in(ann, lyon).", "Ann never lived in Lyon")], 1)],
                      "ask": ["Does Ann live in Lyon?", "Where does Ann live?"], "corrections": True},
}

# F: chains of k links from a person to a quality (development, hand-written), positive and negative last link.
F_ROLES = ["pilot", "traveler", "curious", "patient", "careful"]


def f_case(k: int, positive: bool) -> dict:
    names = F_ROLES[:k - 1]               # k links: the person, k - 1 roles, the quality
    tell = [("Lucas is a pilot.", [_p("pilot(lucas).", "Lucas is a pilot")], 0)]
    for a, b in zip(names, names[1:]):
        art = "an" if b[0] in "aeiou" else "a"
        is_role = b in ("pilot", "traveler")
        tell.append((f"Every {a} is {art + ' ' if is_role else ''}{b}.",
                     [_p(f"{a}(V) => {b}(V).", f"Every {a} is {art + ' ' if is_role else ''}{b}")], 0))
    last = names[-1]
    if positive:
        tell.append((f"Every {last} is lazy.", [_p(f"{last}(V) => lazy(V).", f"Every {last} is lazy")], 0))
    else:
        tell.append((f"No {last} is lazy.", [_p(f"{last}(V) => not lazy(V).", f"No {last} is lazy")], 0))
    return {"tell": tell, "ask": ["Is Lucas lazy?", "Is Lucas a pilot?"], "links": k}


F_CASES = {f"F_chain{k}_{'pos' if pos else 'neg'}": f_case(k, pos) for k in (2, 3, 4, 5) for pos in (True, False)}
CHAIN4 = "F_chain4_neg"     # the case of logbook 197 (4 links: lucas, pilot, traveler, curious, not lazy)


# ------------------------------------------------------------------------------------------------ trace (one version)
def trace(code: str, out: str, grammar_reach: bool, premise_selection: bool = False) -> dict:
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, code)
    import logging
    import warnings
    logging.disable(logging.INFO)
    warnings.filterwarnings("ignore")
    import grandnexus
    assert str(pathlib.Path(grandnexus.__file__).resolve()).startswith(str(pathlib.Path(code).resolve())), grandnexus.__file__
    from grandnexus.cognition.living import LivingMemory
    if grammar_reach:
        init = LivingMemory.__init__

        def init_reach(self, *a, **k):
            init(self, *a, **k)
            if not hasattr(self, "grammar_reach"):
                raise SystemExit("--grammar-reach: this version has no LivingMemory.grammar_reach")
            self.grammar_reach = True
        LivingMemory.__init__ = init_reach
    if premise_selection:                         # logbook 237: the candidate option, exercised on every path
        init_ps = LivingMemory.__init__

        def init_sel(self, *a, **k):
            init_ps(self, *a, **k)
            if not hasattr(self, "premise_selection"):
                raise SystemExit("--premise-selection: this version has no LivingMemory.premise_selection")
            self.premise_selection = True
        LivingMemory.__init__ = init_sel

    def sup(d):
        return [(u["session"], u["journal"], H(u["sentence"])) for u in d.get("support", [])]

    checks = []

    def answer_rec(lm, q):
        d = lm.ask(q, detail=True)
        if premise_selection and "selection" in d:     # logbook 237: full engine + citation replay, kept apart
            import memory_bench
            checks.append(memory_bench.check_answer(lm, d))
        r = {"a": list(d["answer"]) if isinstance(d["answer"], list) else d["answer"], "n": d.get("facts")}
        if "answers" in d:
            r["el"] = [(e["value"], e["polarity"], sup(e), e.get("support_complete")) for e in d["answers"]]
            for k in ("unhandled", "ambiguous"):
                if k in d:
                    r[k] = d[k]
        else:
            r["sup"], r["sc"] = sup(d), d.get("support_complete")
        if "missing" in d:
            r["miss"] = [m["question"] for m in d["missing"]]
        if "conjecture" in d:
            r["conj"] = d["conjecture"]
        for k in ("route", "goal"):
            if k in d:
                r[k] = d[k]
        return r

    def ev_state(epi):
        return sorted((e.content, bool((e.metadata or {}).get("superseded_by")), bool((e.metadata or {}).get("derived")))
                      for e in epi.events.values())

    def facts_state(lm):
        if lm.reader == "grammar":
            lab = lm.lab
            return {"items": [repr(it[:3]) + repr(getattr(it[3], "negated", None) if len(it) > 3 else None) for it in lab.items],
                    "src": [list(s) if s else None for s in lab.src], "events": ev_state(lab.epi)}
        m = lm.mem
        return {"items": list(m.items), "rules": list(m.global_rules), "events": ev_state(m.epi),
                "line_src": {k: [list(x) if x else None for x in v] for k, v in sorted(m.line_src.items())}}

    def hyps(lm):
        return [{k: h[k] for k in sorted(h) if k != "stated"} | {"stated": [(u["session"], u["journal"]) for u in h.get("stated", [])]}
                for h in lm.hypotheses()]

    T: dict = {}
    # A: world v2
    from living_open import world_data
    for seed in SEEDS:
        for w in range(WORLDS):
            world, oq = world_data(seed, w, 12)
            qs = list(dict.fromkeys([q for _f, qq in world.sessions for (_k, q, _g) in qq] + [q for (_s, _k, q, _g) in oq]))
            lm, steps = LivingMemory(reader="grammar"), []
            for s, (facts, _q) in enumerate(world.sessions):
                for f in facts:
                    lm.tell(f, session=s)
                    steps.append({"facts": facts_state(lm), "q": [answer_rec(lm, q) for q in qs]})
            T[f"A_s{seed}_w{w}"] = steps
    # B: multi-role revision
    import revision_multirole as RM
    p0 = RM.P_EXC
    for p_exc in (0.1, 0.25):
        RM.P_EXC = p_exc
        for seed in SEEDS:
            for w in range(WORLDS):
                wd = RM.world_of(seed, w, noisy_change=True)
                for rev in (False, True):
                    lm = LivingMemory(reader="grammar")
                    lm.revision = rev
                    lm.new_session()
                    steps = []
                    for st in wd["steps"]:
                        n, role = st["name"], st["role"]
                        lm.tell(f"{n} is {RM.article(role)} {role}.")
                        pre = answer_rec(lm, f"Is {n} {RM.QUALITY}?")
                        lm.tell(f"{n} is {'' if st['value'] else 'not '}{RM.QUALITY}.")
                        steps.append({"pre": pre, "hyps": hyps(lm), "facts": H(json.dumps(facts_state(lm)))})
                    T[f"B_p{p_exc}_s{seed}_w{w}_rev{int(rev)}"] = steps
    RM.P_EXC = p0
    # C: active question
    import living_active as LA
    orig = LA.boot_grammar
    for seed in SEEDS:
        for w in range(WORLDS):
            _world, initial, pool, heldout = LA.split_world(seed, w)
            for rev in (False, True):
                def bg(rev=rev):
                    gn = orig()
                    gn.core_modules["living_memory"].revision = rev
                    return gn
                LA.boot_grammar = bg
                T[f"C_s{seed}_w{w}_rev{int(rev)}"] = LA.run_copy(initial, pool, heldout, "active", seed, w, LivingMemory.HYP_T)
                LA.boot_grammar = orig
    # D: archived development readings, replayed without a call
    import reader_holdout as RH
    import reader_repair as RR
    from grandnexus.llm_interface.translator_v5 import FakeClient

    def replay_story(st, readings, system, key):
        gn, _tr = RR.boot_system(system, FakeClient([]))       # a question routed to the translator fails: unknown
        lm = gn.core_modules["living_memory"]
        qs = [u["question"] for u in st["units"]]
        steps, j = [], []
        try:
            for t, prog in zip(st["tellings"], readings):
                while sum(1 for e in j if e[0] == "session") <= t["session"]:
                    j.append(["session"])
                j.append(["program", t["text"], prog] if prog != "FAILED READING" else ["failed", t["text"]])
                lm._replay(j)
                steps.append({"facts": facts_state(lm), "q": [answer_rec(lm, q) for q in qs]})
        finally:
            gn.shutdown()
        T[key] = steps

    stories = RH.generate(5, 12, named=False)
    assert RH.sha_of(stories) == "855f45d09b524a57"
    arch = json.loads((RESULTS / "reader_holdout_run_2026-12-11_211415.json").read_text(encoding="utf-8"))
    for side, system in (("before", "before"), ("after", "after5")):
        for st, rec in zip(stories, arch[side]):
            assert rec["id"] == st["id"]
            replay_story(st, [r["program"] for r in rec["readings"]], system, f"D_h5_{side}_{st['id']}")
    st175 = {s["id"]: s for s in RR.n175_stories()}
    rr = json.loads((RESULTS / "reader_repair_rerun175_2026-12-11_150311.json").read_text(encoding="utf-8"))["rerun175"]
    for side in ("before", "after"):
        for rec in rr[side]:
            replay_story(st175[rec["id"]], [r["program"] for r in rec["readings"]], rec["system"], f"D_175_{side}_{rec['id']}")
    # E and F: hand-written cases, both readers (LLM through canned readings, 0 call)
    import reader_compare as RC
    llm_configs = {"E": [("o6r2", 6, 2), ("legacy", 3, 1)], "F": [("r1", 3, 1), ("r0", 2, 0)]}
    for fam, cases in (("E", E_CASES), ("F", F_CASES)):
        for name, case in cases.items():
            runs = [("grammar", None, None, None)] + [(f"llm_{tag}", tag, o, r) for tag, o, r in llm_configs[fam]]
            for label, _tag, onto, rep in runs:
                if label == "grammar":
                    gn, _tr = RC.boot_reader("grammar")
                else:
                    gn, _tr = RC.boot_reader("translator", FakeClient([p for _t, ps, _s in case["tell"] for p in ps]))
                lm = gn.core_modules["living_memory"]
                if label != "grammar":
                    lm.ontology, lm.repair = onto, rep
                    lm._mem = None
                    lm.corrections = bool(case.get("corrections"))
                steps = []
                try:
                    for text, _ps, s in case["tell"]:
                        lm.tell(text, session=s)
                        steps.append({"facts": facts_state(lm), "q": [answer_rec(lm, q) for q in case["ask"]],
                                      "hyps": hyps(lm), "correction": lm.last_correction})
                    if case.get("retract") and label == "grammar":
                        lm.retract(case["retract"])
                        steps.append({"facts": facts_state(lm), "q": [answer_rec(lm, q) for q in case["ask"]], "hyps": hyps(lm)})
                finally:
                    gn.shutdown()
                T[f"{name}_{label}"] = steps
    blob = json.dumps(T, sort_keys=True, default=str)
    pathlib.Path(out).write_text(blob, encoding="utf-8")
    n = sum(len(v) if isinstance(v, list) else 1 for v in T.values())
    if premise_selection:
        pathlib.Path(out).with_suffix(".check.json").write_text(json.dumps(checks), encoding="utf-8")
        bad = [c for c in checks if not c["pass"]]
        print(f"premise selection checks: {len(checks)} closed answers, {len(bad)} fail (full engine or citation replay)")
    print(f"trace: {len(T)} paths, {n} observations, sha {H(blob)}")
    return T


# ------------------------------------------------------------------------------------------------ comparison
def compare(ref: dict, cand: dict, allowed=None) -> dict:
    """Every mismatch (path family, field) with its count and first place; allowed(path, field) -> True for a
    mismatch the protocol allows (reported apart)."""
    bad: dict = {}
    ok: dict = {}

    def note(path, field, where):
        box = ok if allowed and allowed(path, field) else bad
        e = box.setdefault((path.split("_")[0], field), {"count": 0, "first": where, "paths": set()})
        e["count"] += 1
        e["paths"].add(path)

    def walk(x, y, field, path, where):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                walk(x.get(k), y.get(k), f"{field}.{k}", path, where)
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y) and not (field.endswith(".a") or field.endswith(".miss")):
            for a, b in zip(x, y):
                walk(a, b, field, path, where)
        elif x != y:
            note(path, field, where)

    for path in sorted(set(ref) | set(cand)):
        if path not in ref or path not in cand:
            note(path, "<path missing>", path)
            continue
        x, y = ref[path], cand[path]
        if isinstance(x, list):
            if len(x) != len(y):
                note(path, "<steps>", path)
            for s, (a, b) in enumerate(zip(x, y)):
                walk(a, b, "", path, f"{path} step {s}")
        else:
            walk(x, y, "", path, path)
    final = 0
    for path in ref:
        if isinstance(ref[path], list) and path in cand and ref[path] and cand[path]:
            fa = lambda st: [r["a"] for r in st.get("q", [])] + ([st["pre"]["a"]] if "pre" in st else [])
            final += fa(ref[path][-1]) != fa(cand[path][-1])
        elif isinstance(ref[path], dict) and path in cand:
            final += ref[path].get("after") != cand[path].get("after")
    return {"bad": bad, "allowed": ok, "paths_final_answers_differ": final}


def show(c: dict, title: str) -> None:
    print(f"== {title}")
    for label, box in (("MISMATCH", c["bad"]), ("allowed", c["allowed"])):
        for (fam, field), e in sorted(box.items()):
            print(f"  {label:8s} {fam:3s} {field or '<root>':34s} {e['count']:6d} in {len(e['paths'])} paths; first: {e['first']}")
    print(f"  mismatches {sum(e['count'] for e in c['bad'].values())}, allowed {sum(e['count'] for e in c['allowed'].values())}, "
          f"paths whose final answers differ {c['paths_final_answers_differ']}")


def r3_allowed(path: str, field: str) -> bool:
    """R3, option on (logbook 197): the number of statements retrieved anywhere; on the grammar reader of F, the
    chains of 4 links or more (answer, support, missing requests, conjecture)."""
    if field.endswith(".n"):
        return True
    if path.startswith("F_chain") and path.endswith("_grammar") and int(path[7]) >= 4:
        return field.split(".")[-1] in ("a", "sup", "sc", "miss", "conj")
    return False


# ------------------------------------------------------------------------------------------------ the 4-link chain
def chain4(case: str = CHAIN4) -> dict:
    """Logbook 197, option on: on the hand-written 4-link chain, the statements that justify the verdict, and for each
    request the option off makes, whether it becomes useless: the question is decided without it; what adding it to
    what was told would give (same verdict: redundant; contradictory: it would contradict what is told)."""
    sys.path.insert(0, str(ROOT))
    import logging
    import warnings
    logging.disable(logging.INFO)
    warnings.filterwarnings("ignore")
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.memory.living import verdict
    c = F_CASES[case]
    q = c["ask"][0]
    out = {"case": case, "told": [t for t, _p, _s in c["tell"]], "question": q}
    for reach in (False, True):
        lm = LivingMemory(reader="grammar")
        lm.grammar_reach = reach
        for t, _p, s in c["tell"]:
            lm.tell(t, session=s)
        d = lm.ask(q, detail=True)
        out["on" if reach else "off"] = {"answer": d["answer"], "retrieved": d["facts"],
                                        "support": [u["sentence"] for u in d["support"]],
                                        "requests": [m["statements"] for m in d.get("missing", [])], "lm": lm}
    lm = out["on"].pop("lm")
    out["off"].pop("lm")
    goal = lm.extractor.extract(q).goals[0]
    base = list(lm.lab.items)
    out["requests_option_off"] = []
    for sts in out["off"]["requests"]:
        after = sorted({verdict(base + lm._items_of(x), goal) for x in sts})
        out["requests_option_off"].append({"statements": sts, "still_asked_option_on": sts in out["on"]["requests"],
                                           "verdict_if_added": after,
                                           "useless": out["on"]["answer"] in ("yes", "no") and sts not in out["on"]["requests"]})
    return out


def show_chain4(r: dict) -> None:
    print(f"== {r['case']}: " + " ".join(r["told"]) + f"  / {r['question']}")
    for k in ("off", "on"):
        x = r[k]
        print(f"  grammar_reach {k:3s}: {x['answer']:8s} retrieved {x['retrieved']}  justified by: {x['support'] or '-'}  "
              f"requests: {len(x['requests'])}")
    for i, e in enumerate(r["requests_option_off"], 1):
        print(f"  request {i}: {' / '.join(e['statements'])}  -> option on: "
              f"{'useless, not asked' if e['useless'] else 'still asked' if e['still_asked_option_on'] else 'not asked'}; "
              f"if told: {', '.join(e['verdict_if_added'])}")


# ------------------------------------------------------------------------------------------------ driver
def worktree(ref: str) -> pathlib.Path:
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", ref], capture_output=True, text=True, check=True).stdout.strip()
    path = pathlib.Path(tempfile.gettempdir()) / f"gn_ref_{sha[:12]}"
    if not path.exists():
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(path), sha], capture_output=True, check=True)
    return path


def run_trace(code: pathlib.Path, out: pathlib.Path, grammar_reach: bool = False, premise_selection: bool = False) -> dict:
    cmd = [sys.executable, "-W", "ignore", str(pathlib.Path(__file__).resolve()), "trace", "--code", str(code), "--out", str(out)]
    if grammar_reach:
        cmd.append("--grammar-reach")
    if premise_selection:
        cmd.append("--premise-selection")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"trace failed on {code}:\n{r.stderr[-3000:]}")
    for line in r.stdout.strip().splitlines()[:-1]:
        print("  " + line)
    print("  " + r.stdout.strip().splitlines()[-1] + f"  [{code.name}{' +grammar_reach' if grammar_reach else ''}"
          f"{' +premise_selection' if premise_selection else ''}]")
    return json.loads(out.read_text(encoding="utf-8"))


MUTANTS = {   # R1 (logbook 197): file, text, replacement; each must be flagged by the comparison
    "citation_order": ("grandnexus/cognition/living.py", "return [out[k] for k in sorted(out)]",
                       "return [out[k] for k in sorted(out, reverse=True)]"),
    "retirement_reasons": ("grandnexus/memory/induction.py", '"because_of": list(run)', '"because_of": list(reversed(run))'),
    "missing_cap": ("grandnexus/cognition/living.py", "MISSING_CAP = 5 ", "MISSING_CAP = 4 "),
    "grammar_depth2": ("grandnexus/memory/living.py", "class Structured:", "class Structured:  # mutant: depth 2"),
    "one_city_removed": ("grandnexus/memory/living.py", 'if cur and f"lives_in', 'if False and cur and f"lives_in'),
    "cases_negations_dropped": ("grandnexus/cognition/living.py", "quals[x] = not neg", "quals[x] = True"),
}


def make_mutant(ref: pathlib.Path, name: str) -> pathlib.Path:
    dst = pathlib.Path(tempfile.mkdtemp()) / f"mut_{name}"
    shutil.copytree(ref / "grandnexus", dst / "grandnexus")
    f, old, new = MUTANTS[name]
    p = dst / f
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (name, s.count(old))
    s = s.replace(old, new)
    if name == "grammar_depth2":                     # the first find_paths (Structured's) only
        s = s.replace("find_paths(a, b, max_depth=3)", "find_paths(a, b, max_depth=2)", 1)
    p.write_text(s, encoding="utf-8")
    return dst


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trace")
    t.add_argument("--code", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--grammar-reach", action="store_true")
    t.add_argument("--premise-selection", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--ref", default="61b5e2d")
    r.add_argument("--candidate", default="WORKTREE", help="WORKTREE (this checkout) or REF (R0: the reference again)")
    r.add_argument("--grammar-reach", action="store_true", help="R3 option on: the candidate runs with grammar_reach")
    r.add_argument("--premise-selection", action="store_true",
                   help="logbook 237 option on: the candidate runs with premise_selection; only retrieved counts allowed")
    r.add_argument("--save", help="write the summary to this JSON file")
    s = sub.add_parser("selftest")
    s.add_argument("--ref", default="61b5e2d")
    ch = sub.add_parser("chain4")
    ch.add_argument("--case", default=CHAIN4)
    ch.add_argument("--save")
    a = ap.parse_args(argv)
    if a.cmd == "chain4":
        r = chain4(a.case)
        show_chain4(r)
        if a.save:
            pathlib.Path(a.save).write_text(json.dumps(r, indent=1), encoding="utf-8")
        return 0
    if a.cmd == "trace":
        trace(a.code, a.out, a.grammar_reach, a.premise_selection)
        return 0
    ref = worktree(a.ref)
    tmp = pathlib.Path(tempfile.mkdtemp())
    print(f"reference {a.ref} at {ref}")
    R = run_trace(ref, tmp / "ref.json")
    if a.cmd == "selftest":
        flagged = 0
        for name in MUTANTS:
            c = compare(R, run_trace(make_mutant(ref, name), tmp / f"{name}.json"))
            show(c, f"mutant {name}")
            n = sum(e["count"] for e in c["bad"].values())
            flagged += n > 0
        print(f"R1: {flagged}/{len(MUTANTS)} mutants flagged -> {'PASS' if flagged == len(MUTANTS) else 'FAIL'}")
        return 0 if flagged == len(MUTANTS) else 1
    cand = ref if a.candidate == "REF" else ROOT
    C = run_trace(cand, tmp / "cand.json", a.grammar_reach, a.premise_selection)
    c = compare(R, C, r3_allowed if a.grammar_reach else ((lambda p, f: f.endswith(".n")) if a.premise_selection else None))
    if a.save:
        (pathlib.Path(a.save).with_suffix(".traces.json")).write_text(json.dumps({"ref": R, "cand": C}), encoding="utf-8")
    show(c, f"{a.ref} vs {'reference again' if a.candidate == 'REF' else 'working tree'}{' with grammar_reach' if a.grammar_reach else ''}")
    n = sum(e["count"] for e in c["bad"].values())
    print("PASS: 0 mismatch outside what the protocol allows" if n == 0 else f"FAIL: {n} mismatches")
    if a.save:
        pathlib.Path(a.save).write_text(json.dumps({"ref": a.ref, "candidate": a.candidate, "grammar_reach": a.grammar_reach,
            "premise_selection": a.premise_selection,
            "head": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
            "mismatch": {f"{k[0]} {k[1]}": {"count": e["count"], "first": e["first"], "paths": len(e["paths"])} for k, e in c["bad"].items()},
            "allowed": {f"{k[0]} {k[1]}": {"count": e["count"], "first": e["first"], "paths": len(e["paths"])} for k, e in c["allowed"].items()},
            "paths_final_answers_differ": c["paths_final_answers_differ"]}, indent=1), encoding="utf-8")
    return 0 if n == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
