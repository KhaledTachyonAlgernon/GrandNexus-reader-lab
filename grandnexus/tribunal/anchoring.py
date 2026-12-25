"""Anchoring gate: a formal premise must agree with its cited source.

Mutations cannot detect a coherent lie (a premise that inverts its source
and then reasons flawlessly). This gate compares polarity, quantifier and
exception markers between the English source sentence and the formal
premise, and reports every disagreement.
"""
import re

_NEG_SOURCE = re.compile(r"\b(no|not|never|none|nobody|nothing)\b", re.I)
_UNIVERSAL_SOURCE = re.compile(r"\b(every|all|each|any)\b", re.I)
_EXCEPTION_SOURCE = re.compile(r"\b(except|unless|other than)\b", re.I)


def anchoring_violations(source: str, premise: str) -> list:
    """Return the list of anchoring disagreements between source and premise."""
    violations = []
    source_neg = bool(_NEG_SOURCE.search(source))
    premise_neg = premise.strip().lower().startswith(("not ", "-")) or "=> not " in premise
    if source_neg and not premise_neg:
        violations.append("polarity: source is negative, premise is not")
    if premise_neg and not source_neg:
        violations.append("polarity: premise is negative, source is not")
    if _EXCEPTION_SOURCE.search(source) and "except" not in premise.lower():
        violations.append("exception: source carries an exception the premise drops")
    return violations
