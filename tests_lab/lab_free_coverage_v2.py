"""Free-language coverage v2 (laboratory, offline, no paid API).

Pre-registered 2026-12-26 12:23 CET, criterion frozen BEFORE coding.
Extended free-form parser (grandnexus/tribunal/free_forms.py) + Tribunal
anchoring gate certifying every extracted premise, vs grammar reader,
old witness, and parser alone (isolates gate cost), 1 pass/case each.

Set A: 12 free families (PR #4) x 6 FRESH rotations = 72.
Set B: 12 near-miss controls x 4 rotations = 48, truth unknown.
Set C: injected mutations of rule premises extracted on A.
Frozen criterion (C): A asserted >=80% and errors <=2; B asserted
<=2/48; mutated refused >=90% and faithful refused <=10%; gate-v2 +
anchoring suites still pass (checked externally). Old PR #4 set is a
tuning check only. Author-informed regression, NOT a blind rate.
Exit 0 iff frozen criterion passes; failure published as-is.
"""
import re
import sys
from collections import defaultdict

sys.path.insert(0, ".")
sys.path.insert(0, "tests_lab")
from grandnexus.tribunal import anchoring_violations
from grandnexus.tribunal.free_forms import certified, extract_premises, solve
from lab_reader_free_language import FAMILIES, build_pairs, free_text
from lab_strong_witness2 import witness
from grandnexus.cognition.reasoning.text_reasoner import TextReasoner

FRESH = [("Hugo", "baker", "gentle"), ("Ines", "farmer", "honest"),
         ("Paul", "lawyer", "careful"), ("Sara", "painter", "cheerful"),
         ("Leo", "writer", "modest"), ("Nina", "banker", "diligent")]


def art(cls):
    return "an" if cls[0] in "aeiou" else "a"


def split(text):
    parts = [p.strip() for p in text.split(". ") if p.strip()]
    return [p if p.endswith(".") else p + "." for p in parts[:-1]], parts[-1]


def controls(name, cls, prop):
    a = art(cls)
    return {
        "works_as_assistant": f"{name} works as {a} {cls}'s assistant. Every {cls} is {prop}. Is {name} {prop}?",
        "one_of_clients": f"{name} is one of the {cls}'s clients. Every {cls} is {prop}. Is {name} {prop}?",
        "appositive_negated": f"{name}, not {a} {cls}, is here. Every {cls} is {prop}. Is {name} {prop}?",
        "compound_weak": f"{name} is {a} {cls}, and most {cls}s are {prop}. Is {name} {prop}?",
        "definite_plural_mostly": f"{name} is {a} {cls}. The {cls}s are mostly {prop}. Is {name} {prop}?",
        "nominal_sometimes": f"{name} is {a} {cls}. Being {a} {cls} means being {prop} sometimes. Is {name} {prop}?",
        "whoever_usually": f"{name} is {a} {cls}. Whoever is {a} {cls} is usually {prop}. Is {name} {prop}?",
        "provided_might": f"{name} is {a} {cls}. Provided that someone is {a} {cls}, that person might be {prop}. Is {name} {prop}?",
        "person_sometimes": f"{name} is {a} {cls}. If a person is {a} {cls}, then that person is sometimes {prop}. Is {name} {prop}?",
        "anyone_not": f"{name} is {a} {cls}. Anyone who is not {a} {cls} is {prop}. Is {name} {prop}?",
        "not_every": f"{name} is {a} {cls}. Not every {cls} is {prop}. Is {name} {prop}?",
        "is_it_true_might": f"{name} is {a} {cls}. Every {cls} is {prop}. Is it true that {name} might be {prop}?",
    }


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
    set_a = [(fam, free_text(fam, n, c, p),
              "no" if fam == "not_a_single_negative" else "yes")
             for fam in FAMILIES for n, c, p in FRESH]
    set_b = [(fam, text, "unknown")
             for n, c, p in FRESH[:4] for fam, text in controls(n, c, p).items()]
    results = {}
    for label, rows in (("A fresh free (72)", set_a), ("B near-miss (48)", set_b)):
        print(f"\n== Set {label} ==")
        for name, fn in systems.items():
            asserted, errors, fam = score(rows, fn)
            results[(label, name)] = (asserted, errors)
            silent = [f for f, v in sorted(fam.items()) if v[0] == 0]
            print(f"{name:14} asserted={asserted:3d}/{len(rows)} errors={errors}"
                  f"  silent families: {','.join(silent) or '-'}")
    # tuning check on old PR #4 set (not a criterion)
    old = [(p["family"], p["free"], p["truth"]) for p in build_pairs()]
    a, e, _ = score(old, systems["C parser+gate"])
    print(f"\nTuning check, old PR #4 free set: C asserted={a}/48 errors={e}")
    # injected arm on A rule premises
    faithful = {}
    for _, text, _ in set_a:
        sentences, _ = split(text)
        for idx, premise in extract_premises(sentences):
            if "=> " in premise:
                faithful[(sentences[idx], premise)] = True
    pairs = sorted(faithful)
    faithful_refused = sum(bool(anchoring_violations(s, p)) for s, p in pairs)
    mutations = []
    for src, prem in pairs:
        m = re.fullmatch(r"(\w+)\(X\) => (not )?(\w+)\(X\)\.", prem)
        ant, neg, cons = m.group(1), m.group(2) or "", m.group(3)
        mutations.append(("polarity", src, f"{ant}(X) => {'' if neg else 'not '}{cons}(X)."))
        mutations.append(("direction", src, f"{cons}(X) => {neg}{ant}(X)."))
        mutations.append(("exception", src, f"{ant}(X) => {neg}{cons}(X) except zed."))
        mutations.append(("quantifier", f"Some {ant}s are {cons}.", prem))
    by_kind = defaultdict(lambda: [0, 0])
    for kind, src, prem in mutations:
        by_kind[kind][1] += 1
        by_kind[kind][0] += bool(anchoring_violations(src, prem))
    refused = sum(v[0] for v in by_kind.values())
    print(f"\nInjected arm: faithful {len(pairs)} refused={faithful_refused} "
          f"({100*faithful_refused/len(pairs):.1f}%); mutated "
          f"{refused}/{len(mutations)} refused "
          f"({100*refused/len(mutations):.1f}%) by kind " +
          ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(by_kind.items())))
    ca, ce = results[("A fresh free (72)", "C parser+gate")]
    ba, _ = results[("B near-miss (48)", "C parser+gate")]
    checks = {
        "A asserted >=80%": ca >= 0.8 * len(set_a),
        "A errors <=2": ce <= 2,
        "B asserted <=2": ba <= 2,
        "mutated refused >=90%": refused >= 0.9 * len(mutations),
        "faithful refused <=10%": faithful_refused <= 0.1 * len(pairs),
    }
    print("\nFrozen criterion:")
    for k, v in checks.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    ok = all(checks.values())
    print("VERDICT:", "PASS" if ok else "FAIL (published as negative result)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
