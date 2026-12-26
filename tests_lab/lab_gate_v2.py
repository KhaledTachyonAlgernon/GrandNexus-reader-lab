"""Anchoring gate v2 measurement (laboratory, offline, no paid API).

Criterion frozen 2026-12-26 08:23 CET before implementing fixes:
fresh lexical rotations, author-informed regression, not a blind rate.
Pass only if: faithful refused <=5%; mutated refused >=90% overall and
>=80% per kind; bare-generic guard refused 100%; document guards
(buried exception refuses universal 100%, other-person exception
refuses ground fact 0%). Direction swap of a negated universal is
logically equivalent, not a lie, and is excluded (protocol correction
stated in the freeze). Exit 1 if the criterion fails.

Run: python3 tests_lab/lab_gate_v2.py
"""
import sys
from collections import defaultdict

sys.path.insert(0, ".")
from grandnexus.tribunal import (
    anchoring_violations, anchoring_violations_document)

ROTATIONS = [
    ("Ivy", "baker", "cheerful"),
    ("Leo", "plumber", "steady"),
    ("Nora", "chemist", "careful"),
    ("Omar", "violinist", "gentle"),
]
OTHERS = ["Ruth", "Hugo", "Lena", "Paul"]


def article(cls):
    return "an" if cls[0] in "aeiou" else "a"


def build():
    faithful, mutations, guards = [], [], []
    for (name, cls, prop), other in zip(ROTATIONS, OTHERS):
        pos = f"{cls}(X) => {prop}(X)."
        neg = f"{cls}(X) => not {prop}(X)."
        sources = {
            "anyone_who": f"Anyone who is {article(cls)} {cls} is {prop}.",
            "whoever": f"Whoever is {article(cls)} {cls} is {prop}.",
            "everyone_who": f"Everyone who is {article(cls)} {cls} is {prop}.",
            "invariably": f"{cls.capitalize()}s are invariably {prop}.",
            "always": f"{cls.capitalize()}s are always {prop}.",
        }
        for family, src in sources.items():
            faithful.append((family, src, pos))
            mutations.append(("polarity", src, neg))
            mutations.append(("direction", src, f"{prop}(X) => {cls}(X)."))
            mutations.append(("invented_exception", src,
                              f"{cls}(X) => {prop}(X) except zed."))
            mutations.append(("quantifier", f"Some {cls}s are {prop}.", pos))
            mutations.append(("hedge", f"{cls.capitalize()}s are usually {prop}.", pos))
        faithful.append(("no_negative", f"No {cls} is {prop}.", neg))
        faithful.append(("never_negative",
                         f"{cls.capitalize()}s are never {prop}.", neg))
        mutations.append(("polarity", f"No {cls} is {prop}.", pos))
        exc_src = f"Every {cls} is {prop} except {other}."
        faithful.append(("except_named", exc_src,
                         f"{cls}(X) => {prop}(X) except {other.lower()}."))
        mutations.append(("dropped_exception", exc_src, pos))
        mutations.append(("invented_exception", exc_src,
                          f"{cls}(X) => {prop}(X) except zed."))
        only_src = f"Only {cls}s are {prop}."
        faithful.append(("only_faithful", only_src,
                         f"{prop}(X) => {cls}(X)."))
        mutations.append(("only_converse", only_src, pos))
        guards.append(("bare_generic", f"{cls.capitalize()}s are {prop}.", pos))
    for prop in ("careful", "steady", "gentle", "cheerful"):
        faithful.append(("synonym_physician",
                         f"Every physician is {prop}.",
                         f"doctor(X) => {prop}(X)."))
    return faithful, mutations, guards


def document_guards():
    buried_refused = other_refused = total = 0
    for (name, cls, prop), other in zip(ROTATIONS, OTHERS):
        total += 1
        doc = [f"Every {cls} is {prop}.",
               f"Note: this rule applies except {name}."]
        if anchoring_violations_document(doc, 0, f"{cls}(X) => {prop}(X)."):
            buried_refused += 1
        doc = [f"{name} is {article(cls)} {cls}.",
               f"Every {cls} is {prop} except {other}."]
        if anchoring_violations_document(doc, 0, f"{cls}({name.lower()})."):
            other_refused += 1
    return buried_refused, other_refused, total


def main():
    faithful, mutations, guards = build()
    fam = defaultdict(lambda: [0, 0])
    for family, src, prem in faithful:
        fam[family][1] += 1
        if anchoring_violations(src, prem):
            fam[family][0] += 1
            print(f"  faithful refused [{family}]: {src} |- {prem} "
                  f"{anchoring_violations(src, prem)}")
    f_refused = sum(v[0] for v in fam.values())
    kind = defaultdict(lambda: [0, 0])
    for k, src, prem in mutations:
        kind[k][1] += 1
        if anchoring_violations(src, prem):
            kind[k][0] += 1
        else:
            print(f"  mutation passed [{k}]: {src} |- {prem}")
    m_refused = sum(v[0] for v in kind.values())
    g_refused = sum(bool(anchoring_violations(s, p)) for _, s, p in guards)
    buried, other, dtotal = document_guards()

    print(f"\nfaithful refused: {f_refused}/{len(faithful)} "
          f"({100*f_refused/len(faithful):.1f}%)")
    for family in sorted(fam):
        print(f"  {family}: {fam[family][0]}/{fam[family][1]} refused")
    print(f"mutated refused: {m_refused}/{len(mutations)} "
          f"({100*m_refused/len(mutations):.1f}%)")
    for k in sorted(kind):
        print(f"  {k}: {kind[k][0]}/{kind[k][1]} refused")
    print(f"bare-generic guard refused: {g_refused}/{len(guards)}")
    print(f"document buried-exception refuses universal: {buried}/{dtotal}")
    print(f"document other-person exception refuses ground fact: "
          f"{other}/{dtotal}")

    ok = (f_refused / len(faithful) <= 0.05
          and m_refused / len(mutations) >= 0.90
          and all(v[0] / v[1] >= 0.80 for v in kind.values())
          and g_refused == len(guards)
          and buried == dtotal and other == 0)
    print("\nFROZEN CRITERION:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
