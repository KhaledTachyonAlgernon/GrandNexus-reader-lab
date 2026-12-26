"""Relative/pronoun coverage v3 (laboratory, offline, no paid API).

Pre-registered 2026-12-26 13:23 CET, criterion frozen BEFORE coding.
8 NEW syntax families (relative clauses, cleft, among, by-trade, each,
without-exception, pronoun with unique antecedent) x 6 fresh rotations
disjoint from v2, 8 near-miss controls x 4, injected arm including
ground-fact individual swap. Systems R/W/P/C at 1 pass/case.
Author-informed regression, NOT a blind rate.
Exit 0 iff frozen criterion passes; failure published as-is.
"""
import re
import sys
from collections import defaultdict

sys.path.insert(0, ".")
sys.path.insert(0, "tests_lab")
from grandnexus.tribunal import anchoring_violations_document
from grandnexus.tribunal.free_forms import certified, extract_premises, solve
from lab_strong_witness2 import witness
from grandnexus.cognition.reasoning.text_reasoner import TextReasoner

# (name, pronoun, class, property) - disjoint from v2 FRESH
FRESH = [("Marta", "She", "carpenter", "punctual"),
         ("Omar", "He", "chemist", "curious"),
         ("Lena", "She", "gardener", "calm"),
         ("Felix", "He", "musician", "generous"),
         ("Rosa", "She", "teacher", "precise"),
         ("Ivan", "He", "sailor", "brave")]


def art(cls):
    return "an" if cls[0] in "aeiou" else "a"


def families(name, pron, cls, prop):
    a = art(cls)
    return {
        "relative_fact_who": f"{name}, who is {a} {cls}, lives nearby. Every {cls} is {prop}. Is {name} {prop}?",
        "relative_rule_every_person_who": f"{name} is {a} {cls}. Every person who is {a} {cls} is {prop}. Is {name} {prop}?",
        "cleft_fact": f"It is {name} who is {a} {cls}. Every {cls} is {prop}. Is {name} {prop}?",
        "among_fact": f"{name} is among the {cls}s. Every {cls} is {prop}. Is {name} {prop}?",
        "by_trade_fact": f"{name}, {a} {cls} by trade, is here. Every {cls} is {prop}. Is {name} {prop}?",
        "each_rule": f"{name} is {a} {cls}. Each {cls} is {prop}. Is {name} {prop}?",
        "without_exception_rule": f"{name} is {a} {cls}. {cls.capitalize()}s are {prop} without exception. Is {name} {prop}?",
        "pronoun_fact": f"{name} arrived. {pron} is {a} {cls}. Every {cls} is {prop}. Is {name} {prop}?",
    }


def controls(name, pron, cls, prop):
    a = art(cls)
    other = "Clara" if pron == "She" else "Hugo"
    return {
        "relative_fact_negated": f"{name}, who is not {a} {cls}, lives nearby. Every {cls} is {prop}. Is {name} {prop}?",
        "relative_rule_restricted": f"{name} is {a} {cls}. Every person who is {a} {cls} in Paris is {prop}. Is {name} {prop}?",
        "cleft_negated": f"It is not {name} who is {a} {cls}. Every {cls} is {prop}. Is {name} {prop}?",
        "among_clients": f"{name} is among the {cls}'s clients. Every {cls} is {prop}. Is {name} {prop}?",
        "by_trade_assistant": f"{name}, {a} {cls}'s assistant by trade, is here. Every {cls} is {prop}. Is {name} {prop}?",
        "each_usually": f"{name} is {a} {cls}. Each {cls} is usually {prop}. Is {name} {prop}?",
        "few_exceptions": f"{name} is {a} {cls}. {cls.capitalize()}s are {prop}, with few exceptions. Is {name} {prop}?",
        "pronoun_ambiguous": f"{name} met {other}. {pron} is {a} {cls}. Every {cls} is {prop}. Is {name} {prop}?",
    }


def split(text):
    parts = [p.strip() for p in text.split(". ") if p.strip()]
    return [p if p.endswith(".") else p + "." for p in parts[:-1]], parts[-1]


def score(rows, fn):
    asserted = errors = 0
    fam = defaultdict(lambda: [0, 0, 0])
    for family, text, truth in rows:
        sentences, question = split(text)
        ans = fn(sentences, question, text)
        fam[family][2] += 1
        if ans in ("yes", "no"):
            asserted += 1
            fam[family][0] += 1
            if ans != truth:
                errors += 1
                fam[family][1] += 1
    return asserted, errors, fam


def main():
    reader = TextReasoner(mode="grammar")
    systems = {
        "R reader": lambda s, q, t: reader.answer(t, write_back=False)["answer"],
        "W witness": lambda s, q, t: witness(s, q),
        "P parser": lambda s, q, t: solve(s, q)[0],
        "C parser+gate": lambda s, q, t: certified(s, q),
    }
    set_a = [(fam, text, "yes") for n, pr, c, p in FRESH
             for fam, text in families(n, pr, c, p).items()]
    set_b = [(fam, text, "unknown") for n, pr, c, p in FRESH[:4]
             for fam, text in controls(n, pr, c, p).items()]
    results = {}
    for label, rows in (("A new syntax (48)", set_a), ("B near-miss (32)", set_b)):
        print(f"\n== Set {label} ==")
        for name, fn in systems.items():
            asserted, errors, fam = score(rows, fn)
            results[(label, name)] = (asserted, errors)
            silent = [f for f, v in sorted(fam.items()) if v[0] == 0]
            print(f"{name:14} asserted={asserted:3d}/{len(rows)} errors={errors}"
                  f"  silent families: {','.join(silent) or '-'}")
    # Injected arm: premises extracted on A, certified at document level.
    faithful, mutations = [], []
    for _, text, _ in set_a:
        sentences, _ = split(text)
        for idx, premise in extract_premises(sentences):
            faithful.append((sentences, idx, premise))
            m = re.fullmatch(r"(\w+)\(X\) => (not )?(\w+)\(X\)\.", premise)
            if m:
                ant, neg, cons = m.group(1), m.group(2) or "", m.group(3)
                mutations.append(("polarity", sentences, idx,
                                  f"{ant}(X) => {'' if neg else 'not '}{cons}(X)."))
                mutations.append(("direction", sentences, idx,
                                  f"{cons}(X) => {neg}{ant}(X)."))
                mutations.append(("exception", sentences, idx,
                                  f"{ant}(X) => {neg}{cons}(X) except zed."))
                mutations.append(("quantifier", [f"Some {ant}s are {cons}."],
                                  0, premise))
                continue
            g = re.fullmatch(r"(not )?(\w+)\((\w+)\)\.", premise)
            if g:  # individual swap: premise about someone else entirely
                mutations.append(("individual_swap", sentences, idx,
                                  f"{g.group(1) or ''}{g.group(2)}(zed)."))
    faithful_refused = sum(
        bool(anchoring_violations_document(s, i, p)) for s, i, p in faithful)
    by_kind = defaultdict(lambda: [0, 0])
    for kind, s, i, p in mutations:
        by_kind[kind][1] += 1
        by_kind[kind][0] += bool(anchoring_violations_document(s, i, p))
    refused = sum(v[0] for v in by_kind.values())
    swap = by_kind["individual_swap"]
    print(f"\nInjected arm: faithful {len(faithful)} refused={faithful_refused} "
          f"({100*faithful_refused/len(faithful):.1f}%); mutated "
          f"{refused}/{len(mutations)} refused "
          f"({100*refused/len(mutations):.1f}%) by kind " +
          ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(by_kind.items())))
    ca, ce = results[("A new syntax (48)", "C parser+gate")]
    ba, _ = results[("B near-miss (32)", "C parser+gate")]
    checks = {
        "A asserted >=80%": ca >= 0.8 * len(set_a),
        "A errors <=2": ce <= 2,
        "B asserted <=2": ba <= 2,
        "mutated refused >=90%": refused >= 0.9 * len(mutations),
        "individual-swap refused >=90%": swap[1] and swap[0] >= 0.9 * swap[1],
        "faithful refused <=10%": faithful_refused <= 0.1 * len(faithful),
    }
    print("\nFrozen criterion:")
    for k, v in checks.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    ok = all(checks.values())
    print("VERDICT:", "PASS" if ok else "FAIL (published as negative result)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
