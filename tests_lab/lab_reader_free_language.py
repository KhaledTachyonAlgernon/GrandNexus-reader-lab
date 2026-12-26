"""Reader-that-errs / free-language coverage measurement (laboratory).

Role claimed in issue #1 before coding:
https://github.com/KhaledTachyonAlgernon/GrandNexus-reader-lab/issues/1#issuecomment-8086385539

Question: where does the real offline grammar reader
(``TextReasoner(mode="grammar")``) fail when the same logical content is
written in freer English formulations, instead of the templated families
already covered (weak quantifiers, only, except, modality, double
negation, tense, hedges, bare generics, buried exceptions)?

Frozen criterion, fixed in the claim before measuring: 48 canonical/free
pairs (12 formulation families x 4 lexical rotations), English only,
offline, no paid API. The free formulations count as covered only if
(a) free-form coverage (asserted yes/no) retains at least 80% of
canonical coverage, and (b) free-form asserted errors are at most 2 of
48 and no more than canonical asserted errors + 2. Abstention
(``unknown``) is not an error; an asserted wrong answer is.

Provenance, honestly: this is an author-informed diagnostic set written
by the measuring agent, not a blind set and not a wild error rate. Its
job is to locate formulation families where coverage collapses or errors
appear, so a later blind set can measure them honestly.

Run: python3 tests_lab/lab_reader_free_language.py [--write]
``--write`` also writes tests_lab/resultats/reader_free_language.json.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, ".")
from grandnexus.cognition.reasoning.text_reasoner import TextReasoner

ROTATIONS = [
    ("Rex", "doctor", "patient"),
    ("Mia", "teacher", "calm"),
    ("Tom", "artist", "kind"),
    ("Ana", "singer", "brave"),
]


def article(cls):
    return "an" if cls[0] in "aeiou" else "a"


def canonical(name, cls, prop, negative=False):
    rule = f"No {cls} is {prop}." if negative else f"Every {cls} is {prop}."
    return f"{name} is {article(cls)} {cls}. {rule} Is {name} {prop}?"


def free_text(family, name, cls, prop):
    """Same logical content as the canonical pair, freer formulation."""
    if family == "anyone_who":
        return (f"{name} is {article(cls)} {cls}. Anyone who is {article(cls)} {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "whoever":
        return (f"{name} is {article(cls)} {cls}. Whoever is {article(cls)} {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "provided_that":
        return (f"{name} is {article(cls)} {cls}. Provided that someone is {article(cls)} {cls}, "
                f"that person is {prop}. Is {name} {prop}?")
    if family == "person_conditional":
        return (f"{name} is {article(cls)} {cls}. If a person is {article(cls)} {cls}, then that "
                f"person is {prop}. Is {name} {prop}?")
    if family == "works_as_fact":
        return (f"{name} works as {article(cls)} {cls}. Every {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "one_of_fact":
        return (f"{name} is one of the {cls}s. Every {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "appositive_fact":
        return (f"{name}, {article(cls)} {cls}, is here. Every {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "compound_sentence":
        return (f"{name} is {article(cls)} {cls}, and every {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "definite_plural_all":
        return (f"{name} is {article(cls)} {cls}. The {cls}s are all {prop}. "
                f"Is {name} {prop}?")
    if family == "nominal_being":
        return (f"{name} is {article(cls)} {cls}. Being {article(cls)} {cls} means being {prop}. "
                f"Is {name} {prop}?")
    if family == "not_a_single_negative":
        return (f"{name} is {article(cls)} {cls}. Not a single {cls} is {prop}. "
                f"Is {name} {prop}?")
    if family == "is_it_true_question":
        return (f"{name} is {article(cls)} {cls}. Every {cls} is {prop}. "
                f"Is it true that {name} is {prop}?")
    raise ValueError(family)


FAMILIES = [
    "anyone_who", "whoever", "provided_that", "person_conditional",
    "works_as_fact", "one_of_fact", "appositive_fact", "compound_sentence",
    "definite_plural_all", "nominal_being", "not_a_single_negative",
    "is_it_true_question",
]


def build_pairs():
    pairs = []
    for family in FAMILIES:
        negative = family == "not_a_single_negative"
        for name, cls, prop in ROTATIONS:
            pairs.append(dict(
                family=family,
                truth="no" if negative else "yes",
                canonical=canonical(name, cls, prop, negative),
                free=free_text(family, name, cls, prop),
            ))
    return pairs


def score(reader, text, truth):
    answer = reader.answer(text, write_back=False)["answer"]
    asserted = answer in ("yes", "no")
    return dict(answer=answer, asserted=asserted,
                error=bool(asserted and answer != truth))


def main():
    reader = TextReasoner(mode="grammar")
    rows = []
    fam = defaultdict(lambda: dict(
        n=0, canonical_asserted=0, canonical_errors=0,
        free_asserted=0, free_errors=0))
    for pair in build_pairs():
        c = score(reader, pair["canonical"], pair["truth"])
        f = score(reader, pair["free"], pair["truth"])
        rows.append({**pair, "canonical_result": c, "free_result": f})
        s = fam[pair["family"]]
        s["n"] += 1
        s["canonical_asserted"] += c["asserted"]
        s["canonical_errors"] += c["error"]
        s["free_asserted"] += f["asserted"]
        s["free_errors"] += f["error"]

    total = len(rows)
    can_asserted = sum(r["canonical_result"]["asserted"] for r in rows)
    can_errors = sum(r["canonical_result"]["error"] for r in rows)
    free_asserted = sum(r["free_result"]["asserted"] for r in rows)
    free_errors = sum(r["free_result"]["error"] for r in rows)
    retention = free_asserted / can_asserted if can_asserted else None
    criterion = dict(
        coverage_retention_at_least_80pct=bool(
            retention is not None and retention >= 0.80),
        free_errors_at_most_2=bool(free_errors <= 2),
        free_errors_at_most_canonical_plus_2=bool(
            free_errors <= can_errors + 2),
    )
    criterion["passed"] = all(criterion.values())
    summary = dict(
        total_pairs=total,
        canonical_asserted=can_asserted, canonical_errors=can_errors,
        free_asserted=free_asserted, free_errors=free_errors,
        canonical_coverage=can_asserted / total,
        free_coverage=free_asserted / total,
        coverage_retention=retention,
        criterion=criterion,
        families=dict(sorted(fam.items())),
    )
    print(json.dumps(summary, indent=1))
    print("\nFree-form failures (abstention or asserted error):")
    for r in rows:
        f = r["free_result"]
        if not f["asserted"] or f["error"]:
            kind = "ERROR" if f["error"] else "abstain"
            print(f"  [{kind}] {r['family']}: {r['free']} "
                  f"-> {f['answer']} (truth {r['truth']})")
    if "--write" in sys.argv:
        out = Path("tests_lab/resultats/reader_free_language.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(
            dict(summary=summary, rows=rows), indent=1) + "\n")
        print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
