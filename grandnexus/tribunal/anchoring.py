"""Anchoring gate: a formal premise must agree with its cited source.

Mutations cannot detect a coherent lie (a premise that inverts its source
and then reasons flawlessly). This gate compares the English source
sentence with the formal premise and reports every disagreement it can
see: polarity, quantifier strength, exceptions, modality, conditionality
and whether the premise's predicates appear in the cited source at all.

It is deliberately a refusal gate, not a translator: when the source says
less than the premise claims (some, most, may, if, only, except...), the
premise is not anchored and certification must abstain. Known limits,
left for the reader work: synonym paraphrases (physician/doctor) refuse
safely rather than pass, and an exception buried in a *different*
sentence than the cited one is invisible here -- citation completeness
is a document-level check this gate cannot do.
"""
import re

_NEG_SOURCE = re.compile(r"\b(no|not|never|none|nobody|nothing)\b")
_EXCEPTION_SOURCE = re.compile(
    r"\b(except|unless|other than|apart from|excluding|"
    r"with the exception of|but not|save for)\b")
_WEAK_QUANTIFIER = re.compile(r"\b(some|most|few|many|several)\b")
_PARTIAL_NEGATION = re.compile(r"\bnot (every|all|each)\b")
_MODAL_SOURCE = re.compile(r"\b(may|might|could|possibly|perhaps)\b")
_ONLY_SOURCE = re.compile(r"\bonly ([a-z]+)\b")
_PREDICATE = re.compile(r"([a-z][a-z_]*)\s*\(")
_PREMISE_NEG = re.compile(r"(?:=>|->|:-)\s*(?:not\b|~|¬|-)|^\s*(?:not\b|~|¬|-)")
_IDIOMS = [
    (re.compile(r"\bno exceptions?\b"), ""),        # "no exceptions" affirms
    (re.compile(r"\bwithout exception\b"), ""),
    (re.compile(r"\bnot only\b"), ""),              # "not only X but also Y"
    (re.compile(r"\bbut not ([a-z]+)\b"), r"except \1"),  # exception, not polarity
]
_GENERIC_PREDICATES = {"is", "has", "have", "be"}


def _stem(word: str) -> str:
    if word.endswith("ies") and len(word) > 3:
        return word[:-3] + "y"
    return word[:-1] if word.endswith("s") and len(word) > 1 else word


def anchoring_violations(source: str, premise: str) -> list:
    """Return the list of anchoring disagreements between source and premise."""
    violations = []
    src = source.lower()
    for pattern, replacement in _IDIOMS:
        src = pattern.sub(replacement, src)
    premise_l = premise.strip().lower()
    universal = "=>" in premise or "->" in premise
    premise_neg = bool(_PREMISE_NEG.search(premise_l))

    # Partial negation ("not every") licenses neither universal polarity.
    if _PARTIAL_NEGATION.search(src) and universal:
        violations.append(
            "quantifier: source is partially negative, premise is universal")
    elif universal and _WEAK_QUANTIFIER.search(src):
        violations.append(
            "quantifier: source is weaker than the universal premise")

    # "Only doctors are patient" restricts the consequent; reading it as
    # doctor(X) => patient(X) asserts the converse.
    only = _ONLY_SOURCE.search(src)
    if only and universal:
        antecedent = _PREDICATE.search(premise_l)
        if antecedent and _stem(only.group(1)) == _stem(antecedent.group(1)):
            violations.append(
                "quantifier: 'only' source read as its converse")

    source_neg = bool(_NEG_SOURCE.search(src))
    if source_neg and not premise_neg and not _PARTIAL_NEGATION.search(src):
        violations.append("polarity: source is negative, premise is not")
    if premise_neg and not source_neg:
        violations.append("polarity: premise is negative, source is not")

    if _EXCEPTION_SOURCE.search(src) and "except" not in premise_l:
        violations.append("exception: source carries an exception the premise drops")

    if universal and _MODAL_SOURCE.search(src):
        violations.append("modality: source is hedged, premise is definite")
    if universal and src.lstrip().startswith("if "):
        violations.append("conditional: individual conditional read as universal")

    # False citation: every premise predicate must be anchored in the
    # cited sentence (stemmed, so doctors/doctor agree).
    source_stems = {_stem(w) for w in re.findall(r"[a-z]+", src)}
    for predicate in _PREDICATE.findall(premise_l):
        head = predicate.split("_")[0]
        if head in _GENERIC_PREDICATES:
            continue
        if _stem(head) not in source_stems and head not in source_stems:
            violations.append(
                f"citation: predicate '{predicate}' does not appear in the source")
    return violations
