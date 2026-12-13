#!/usr/bin/env python
"""
First "what if...?" prototype (logbook 225-226, sandbox). Offline, 0 API call, grammar reader, path_conjectures off.

The original living memory is never touched: its journal is deep-copied and replayed into a new, isolated LivingMemory
(own extractor, same reader and options); the hypothesis (retract told sentences, tell new ones) is applied to the copy
only. Every answer given under the hypothesis is labelled COUNTERFACTUAL; a cited sentence that the hypothesis added is
marked HYPOTHESIS. The premise that explains a change = the retracted sentences in the original answer's support plus
the added sentences in the counterfactual answer's support.

    python -W ignore tools/what_if.py              # the three scenarios of logbook 225, checks W0-W7, trace + JSON
    python -W ignore tools/what_if.py --selftest   # only the mutants M1 / M2 (W6)

Library use:  what_if(lm, question, retract=[...], tell=[...]) -> dict (see the function).
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grandnexus.cognition.living import LivingMemory                                           # noqa: E402

LABEL = "COUNTERFACTUAL"
OPTIONS = ("ontology", "question_note", "repair", "corrections", "revision", "grammar_reach", "path_conjectures")
OUT = ROOT / "tests_lab" / "resultats" / "what_if" / "what_if_trial.json"
TRACE = ROOT / "docs" / "sandbox" / "what_if_trace.txt"

# ---- the hand-written case of logbook 225 (one sentence per telling)
SESSIONS = [["Bob is a baker.", "Every baker is calm.", "Bob lives in Rome.", "Ann lives in Lyon.", "Carol is a pilot.",
             "Ann is a nurse."],
            ["Ann lives in Paris."]]
REFERENCE = ["Is Bob calm?", "Is Bob a baker?", "Does Ann live in Paris?", "Does Ann live in Lyon?", "Where does Ann live?",
             "Where did Ann live before?", "Is Carol calm?", "Is Carol a pilot?", "Is Ann a nurse?", "Does Bob live in Rome?",
             "Is Ann calm?"]
SCENARIOS = [
    {"id": "S1", "title": "retract the unique premise", "question": "Where does Ann live?",
     "retract": ["Ann lives in Paris."], "tell": []},
    {"id": "S2", "title": "explicit addition", "question": "Is Carol calm?", "retract": [], "tell": ["Carol is a baker."]},
    {"id": "S3", "title": "modification without effect", "question": "Is Bob calm?",
     "retract": ["Bob lives in Rome."], "tell": ["Bob lives in Nice."]},
]


# ---- the prototype
def isolated_copy(lm: LivingMemory, drop_last: bool = False) -> LivingMemory:
    """A new LivingMemory rebuilt by replaying a deep copy of lm's journal (no call, nothing shared with lm).
    drop_last: mutant M2 of logbook 225 (the last journal entry is lost)."""
    if lm.reader != "grammar" or lm.translator is not None:
        raise ValueError("what_if: grammar reader only (logbook 225)")
    cp = LivingMemory(reader="grammar")
    for k in OPTIONS:
        setattr(cp, k, copy.deepcopy(getattr(lm, k)))
    journal = copy.deepcopy(lm.journal)
    cp._replay(journal[:-1] if drop_last else journal)
    return cp


def answer(lm: LivingMemory, question: str) -> dict:
    """Answer + support (sentence, session, journal position) of a question, open or yes/no, comparable as data."""
    d = lm.ask(question, detail=True)
    if "answers" in d:                                   # open question: one support per element
        sup = sorted({(s["journal"], s["session"], s["sentence"]) for a in d["answers"] for s in a["support"]})
        return {"answer": list(d["answer"]), "support": [list(s) for s in sup]}
    return {"answer": d["answer"], "support": [[s["journal"], s["session"], s["sentence"]] for s in d.get("support", [])]}


def what_if(lm: LivingMemory, question: str, retract=(), tell=(), cp: LivingMemory | None = None) -> dict:
    """The answer GrandNexus gives (on lm, untouched) and the answer under the hypothesis (on an isolated copy).
    Returns {"label", "question", "hypothesis", "knows", "under_hypothesis", "changed", "because", "copy_journal"}."""
    cp = isolated_copy(lm) if cp is None else cp
    base = len(cp.journal)                               # journal positions >= base were added by the hypothesis
    knows = answer(lm, question)
    done = []
    for s in retract:
        n = cp.retract(s)
        done.append({"retract": s, "tellings": n})
    if tell:
        cp.new_session()                                 # the hypothesis is told after everything GrandNexus knows
    for s in tell:
        done.append({"tell": s, "statements": cp.tell(s)})
    under = answer(cp, question)
    for s in under["support"]:
        s.append("HYPOTHESIS" if s[0] >= base else "told")
    removed = {GN.norm(s) for s in retract}
    because = [{"premise": s[2], "session": s[1], "how": "retracted under the hypothesis"}
               for s in knows["support"] if GN.norm(s[2]) in removed]
    because += [{"premise": s[2], "session": s[1], "how": "added under the hypothesis"}
                for s in under["support"] if s[3] == "HYPOTHESIS"]
    changed = (knows["answer"], [s[2] for s in knows["support"]]) != (under["answer"], [s[2] for s in under["support"]])
    return {"label": LABEL, "question": question, "hypothesis": done, "knows": knows, "under_hypothesis": under,
            "changed": changed, "because": because or "no premise of this answer was changed",
            "copy_journal": copy.deepcopy(cp.journal)}


class GN:
    @staticmethod
    def norm(s: str) -> str:
        return LivingMemory._norm(s)


# ---- checks
def build() -> LivingMemory:
    lm = LivingMemory(reader="grammar")
    for ses in SESSIONS:
        lm.new_session()
        for s in ses:
            lm.tell(s)
    return lm


def snapshot(lm: LivingMemory) -> dict:
    return {"journal": copy.deepcopy(lm.journal), "items": [repr(x) for x in lm.lab.items], "src": list(lm.lab.src),
            "sources": copy.deepcopy(lm.sources), "answers": {q: answer(lm, q) for q in REFERENCE}}


def shares_object(a: LivingMemory, b: LivingMemory) -> bool:
    if a is b:
        return True
    pairs = [(a.journal, b.journal), (a.sources, b.sources), (a.texts, b.texts), (a.lab, b.lab), (a.lab.items, b.lab.items),
             (a.lab.src, b.lab.src), (a.lab.graph, b.lab.graph), (a.lab.epi, b.lab.epi), (a.extractor, b.extractor)]
    return any(x is y for x, y in pairs)


def w1(lm: LivingMemory, cp: LivingMemory) -> tuple:
    diff = [q for q in REFERENCE if answer(lm, q) != answer(cp, q)]
    return cp.journal == lm.journal and not diff, diff


def w5(lm: LivingMemory, snap: dict, cp: LivingMemory) -> tuple:
    now = snapshot(lm)
    bad = [k for k in ("journal", "items", "src", "sources") if now[k] != snap[k]]
    bad += [f"answer:{q}" for q in REFERENCE if now["answers"][q] != snap["answers"][q]]
    if shares_object(lm, cp):
        bad.append("shared object")
    return not bad, bad


def word_guess(question: str, changed_sentences: list) -> bool:
    """Dumb control (no criterion): the answer changes iff a changed sentence shares a capitalised name with the question."""
    names = {w.strip("?.,") for w in question.split() if w[:1].isupper()} - {"Is", "Does", "Where", "Who", "What"}
    return any(n in s.split() or n + "." in s.split() for s in changed_sentences for n in names)


def selftest() -> dict:
    lm = build()
    snap = snapshot(lm)
    # M1: the "copy" is the original itself -> W5 must fail
    m1 = what_if(lm, "Where does Ann live?", retract=["Ann lives in Paris."], cp=lm)
    m1_caught = not w5(lm, snap, lm)[0]
    lm = build()
    m2_caught = not w1(lm, isolated_copy(lm, drop_last=True))[0]
    return {"M1_caught": m1_caught, "M1_under": m1["under_hypothesis"]["answer"], "M2_caught": m2_caught}


def fmt_support(sup: list) -> list:
    return [f"  - \"{s[2]}\" (session {s[1]}{', ' + s[3] if len(s) > 3 else ''})" for s in sup] or ["  - (nothing cited)"]


def trace_block(sc: dict, r: dict) -> list:
    k, u = r["knows"], r["under_hypothesis"]
    hyp = "; ".join(f"retract \"{h['retract']}\"" if "retract" in h else f"tell \"{h['tell']}\"" for h in r["hypothesis"])
    left = [f"GrandNexus knows: {k['answer']}"] + fmt_support(k["support"])
    right = [f"[{LABEL}] under the hypothesis: {u['answer']}"] + fmt_support(u["support"])
    w = max(len(x) for x in left) + 3
    lines = [f"== {sc['id']} {sc['title']}: \"{sc['question']}\"", f"   hypothesis (copy only): {hyp}"]
    for i in range(max(len(left), len(right))):
        a = left[i] if i < len(left) else ""
        b = right[i] if i < len(right) else ""
        lines.append(f"   {a.ljust(w)}| {b}")
    because = r["because"] if isinstance(r["because"], str) else "; ".join(
        f"\"{b['premise']}\" (session {b['session']}) {b['how']}" for b in r["because"])
    lines.append(f"   changed: {'yes' if r['changed'] else 'no'}; because: {because}")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    st = selftest()
    print(f"W6 mutants: M1 (copy = original) caught {st['M1_caught']}; M2 (last journal entry lost) caught {st['M2_caught']}")
    if a.selftest:
        return 0 if st["M1_caught"] and st["M2_caught"] else 1

    lm = build()
    checks, results, trace = {}, [], []
    w0 = lm.reader == "grammar" and lm.translator is None and lm.path_conjectures is False
    checks["W0"] = w0
    print(f"W0 pre-flight (grammar reader, no translator, path_conjectures off): {'PASS' if w0 else 'FAIL'}")
    if not w0:
        print("STOP: pre-flight failed")
        return 1
    trace.append("What if...? (logbook 225-226) -- left: what GrandNexus knows (original memory, untouched); right: the answer "
                 f"on an isolated replayed copy under the hypothesis, labelled {LABEL}.")
    trace.append("Told: " + " | ".join(f"session {i}: " + " ".join(s) for i, s in enumerate(SESSIONS)))
    w1_all, w5_all = True, True
    for sc in SCENARIOS:
        snap = snapshot(lm)
        cp = isolated_copy(lm)                           # a fresh copy of the original for every scenario (W6 of the plan)
        ok1, diff1 = w1(lm, cp)
        ok1 = ok1 and not shares_object(lm, cp) and cp.path_conjectures is False
        w1_all &= ok1
        r = what_if(lm, sc["question"], retract=sc["retract"], tell=sc["tell"], cp=cp)
        ok5, bad5 = w5(lm, snap, cp)
        w5_all &= ok5
        k, u = r["knows"], r["under_hypothesis"]
        if sc["id"] == "S1":
            ok = (len(k["support"]) == 1 and k["support"][0][2] == sc["retract"][0] and r["hypothesis"][0]["tellings"] == 1
                  and k["answer"] == ["paris"] and u["answer"] == ["lyon"] and isinstance(r["because"], list)
                  and [(b["premise"], b["session"]) for b in r["because"]] == [(sc["retract"][0], k["support"][0][1])]
                  and all(s[2] != sc["retract"][0] for s in u["support"]))
            checks["W2"] = ok
        elif sc["id"] == "S2":
            sents = {(s[2], s[3]) for s in u["support"]}
            ok = (k["answer"] == "unknown" and u["answer"] == "yes" and ("Carol is a baker.", "HYPOTHESIS") in sents
                  and ("Every baker is calm.", "told") in sents and isinstance(r["because"], list)
                  and [b["premise"] for b in r["because"]] == ["Carol is a baker."])
            checks["W3"] = ok
        else:
            ok = (k["answer"] == u["answer"] == "yes" and [s[2] for s in k["support"]] == [s[2] for s in u["support"]]
                  and not r["changed"] and r["because"] == "no premise of this answer was changed")
            checks["W4"] = ok
        guess = word_guess(sc["question"], sc["retract"] + sc["tell"])
        print(f"{sc['id']} {sc['title']}: W1 {'PASS' if ok1 else 'FAIL ' + str(diff1)} | "
              f"{'W2' if sc['id'] == 'S1' else 'W3' if sc['id'] == 'S2' else 'W4'} {'PASS' if ok else 'FAIL'} | "
              f"W5 {'PASS' if ok5 else 'FAIL ' + str(bad5)} | word guess 'changes' {guess}, actual {r['changed']}")
        trace += [""] + trace_block(sc, r)
        trace.append(f"   original checked after the scenario: journal {len(lm.journal)} entries, {len(lm.lab.items)} statements, "
                     f"{len(REFERENCE)} reference answers + supports {'unchanged' if ok5 else 'CHANGED ' + str(bad5)}")
        results.append({"scenario": sc, "result": r, "W1": ok1, "W1_diff": diff1, "W5": ok5, "W5_bad": bad5,
                        "word_guess_changes": guess})
    checks["W1"], checks["W5"] = w1_all, w5_all
    checks["W6"] = st["M1_caught"] and st["M2_caught"]
    gdiff = subprocess.run(["git", "diff", "--name-only", "origin/main", "--", "grandnexus"], cwd=ROOT,
                           capture_output=True, text=True).stdout.split()
    checks["W7_core_unchanged"] = not gdiff
    print(f"W7 (part): files under grandnexus/ changed vs origin/main: {gdiff or 'none'} (tests_lab, boot_profiles: separate commands)")
    print("\n".join(trace))
    for c in ("W0", "W1", "W2", "W3", "W4", "W5", "W6", "W7_core_unchanged"):
        print(f"{c}: {'PASS' if checks[c] else 'FAIL'}")
    if not a.no_write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({"logbook": "225-226", "told": SESSIONS, "reference": REFERENCE,
                                   "reference_answers": snapshot(lm)["answers"], "selftest": st, "checks": checks,
                                   "scenarios": results}, indent=1, ensure_ascii=False), encoding="utf-8")
        TRACE.write_text("\n".join(trace) + "\n", encoding="utf-8")
        print(f"written {OUT.relative_to(ROOT)} and {TRACE.relative_to(ROOT)}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
