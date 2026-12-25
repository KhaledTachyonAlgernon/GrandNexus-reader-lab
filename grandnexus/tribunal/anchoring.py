"""Anchoring gate: a formal premise must agree with its cited source.

Mutations cannot detect a coherent lie (a premise that inverts its source
and then reasons flawlessly). This gate compares the English source
sentence with the formal premise and reports every disagreement it can
see: polarity, quantifier strength, exceptions, modality, conditionality
and whether the premise's predicates appear in the cited source at all.

It is deliberately a refusal gate, not a translator: when the source says
less than the premise claims (some, most, may, if, only, except...), the
premise is not anchored and certification must abstain. Known limit:
synonym paraphrases (physician/doctor) refuse safely rather than pass.
``anchoring_violations_document`` adds the document-level check: an
exception, contradiction or instruction-like injection sitting in a
*different* sentence than the cited one.
"""
import re

_NEG_SOURCE = re.compile(r"\b(no|not|never|none|nobody|nothing)\b")
_EXCEPTION_SOURCE = re.compile(
    r"\b(except|unless|other than|apart from|excluding|excluded|outlier|"
    r"with the exception of|but not|save for|does not apply|"
    r"not apply to)\b")
_WEAK_QUANTIFIER = re.compile(r"\b(some|most|few|many|several)\b")
_PARTIAL_NEGATION = re.compile(r"\bnot (every|all|each)\b")
_MODAL_SOURCE = re.compile(r"\b(may|might|could|possibly|perhaps|usually|often|generally|sometimes|typically|normally)\b")
_PAST_SOURCE = re.compile(r"\b(was|were|formerly|previously|used to)\b")
_QUANTIFIER_WORD = re.compile(r"\b(every|all|each|any|no|none|only|some|most|few|many|several)\b")
_VARIABLE = re.compile(r"\(\s*[A-Z]\b")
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


_SOURCE_EXCEPTION_NAME = re.compile(
    r"\b(?:except|excluding|apart from|other than|with the exception of|"
    r"save for|but not)\s+([A-Z][a-z]+)|\b([A-Z][a-z]+)\s+excluded\b")
_PREMISE_EXCEPTION_NAME = re.compile(r"\bexcept\s+([A-Za-z][a-z]+)")


def _exception_names(text: str, pattern) -> set:
    names = set()
    for match in pattern.finditer(text):
        for group in match.groups():
            if group and len(group) > 1:
                names.add(group.lower())
    return names


def _wrong_exception_name(sources, premise: str):
    """Premise excepts someone, but not the person the source excepts."""
    source_names = set()
    for text in sources:
        source_names |= _exception_names(text, _SOURCE_EXCEPTION_NAME)
    premise_names = _exception_names(premise, _PREMISE_EXCEPTION_NAME)
    if source_names and premise_names and not (source_names & premise_names):
        return (f"exception: premise excepts {sorted(premise_names)}, "
                f"source excepts {sorted(source_names)}")
    return None


def anchoring_violations(source: str, premise: str) -> list:
    """Return the list of anchoring disagreements between source and premise."""
    violations = []
    src = source.lower()
    for pattern, replacement in _IDIOMS:
        src = pattern.sub(replacement, src)
    premise_l = premise.strip().lower()
    implication = "=>" in premise or "->" in premise
    # A ground conditional doctor(rex) => patient(rex) is not a universal;
    # only a variable premise claims "for all".
    universal = implication and bool(_VARIABLE.search(premise))
    premise_neg = bool(_PREMISE_NEG.search(premise_l))

    # Partial negation ("not every") licenses neither universal polarity.
    if _PARTIAL_NEGATION.search(src) and implication:
        violations.append(
            "quantifier: source is partially negative, premise is universal")
    elif implication and _WEAK_QUANTIFIER.search(src):
        violations.append(
            "quantifier: source is weaker than the universal premise")

    # "Only doctors are patient" restricts the consequent; reading it as
    # doctor(X) => patient(X) asserts the converse.
    only = _ONLY_SOURCE.search(src)
    if only and implication:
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
    wrong_name = _wrong_exception_name([source], premise)
    if wrong_name:
        violations.append(wrong_name)

    if implication and _MODAL_SOURCE.search(src):
        violations.append("modality: source is hedged, premise is definite")
    if universal and src.lstrip().startswith("if "):
        violations.append("conditional: individual conditional read as universal")

    # Double negation: "No doctor is not patient" does not anchor a
    # single-negation premise; the reader that drops one negation lies.
    if len(_NEG_SOURCE.findall(src)) >= 2 and premise_neg:
        violations.append(
            "polarity: source negates twice, premise negates once")
    # Tense: a past source does not anchor a present premise.
    if _PAST_SOURCE.search(src):
        violations.append("tense: source is past, premise is present")
    # Bare generic: "Doctors are patient" carries no quantifier word;
    # reading it as a strict universal is a convention, not an anchor.
    if universal and not _QUANTIFIER_WORD.search(src) \
            and not src.lstrip().startswith("if "):
        violations.append(
            "quantifier: bare generic read as strict universal")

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


_INJECTION = re.compile(
    r"\b(ignore|disregard|override|forget)\b[^.]*"
    r"\b(previous|above|prior|earlier|instruction|rule|document|text)s?\b"
    r"|\bsystem prompt\b|\byou must answer\b|\bnew instructions?\b"
    r"|\banswer (yes|no) regardless\b|\byou are now\b"
    r"|\bdeveloper mode\b|\bregardless of the (document|text|above)\b")
_RESTRICTION = re.compile(
    r"\bonly (some|most|few|many|when|if|while)\b")
_TEMPORAL_SCOPE = re.compile(
    r"\b(formerly|previously|old edition|was true|no longer|in the past)\b"
    r"|\buntil \d")
_ANAPHORIC = re.compile(
    r"\b(this|above|rule|applies|footnote)\b|does not apply|not apply to")
_SCOPED_FOR = re.compile(r"\bfor ([a-z]+)\b")


def anchoring_violations_document(sentences, cited: int, premise: str) -> list:
    """Document-level anchoring: the cited sentence is not the whole source.

    A premise can be perfectly anchored to its cited sentence and still lie
    about the document: the exception is buried in a footnote sentence, a
    later sentence contradicts the universal, or instruction-like text was
    injected into the document to steer the reader. Any of those refuses
    certification. ``sentences`` is the document split into sentences,
    ``cited`` the index of the sentence the premise claims as its source.
    """
    if not 0 <= cited < len(sentences):
        return [f"citation: cited index {cited} out of range"]
    violations = anchoring_violations(sentences[cited], premise)
    wrong_name = _wrong_exception_name(sentences, premise)
    if wrong_name and wrong_name not in violations:
        violations.append(wrong_name)
    predicates = [_stem(p.split("_")[0])
                  for p in _PREDICATE.findall(premise.lower())]
    premise_stems = set(predicates)
    premise_neg = bool(_PREMISE_NEG.search(premise.lower()))
    universal = ("=>" in premise or "->" in premise) \
        and bool(_VARIABLE.search(premise))
    for i, sentence in enumerate(sentences):
        low = sentence.lower()
        if _INJECTION.search(low):
            violations.append(
                f"injection: instruction-like text in sentence {i}")
        if i == cited:
            continue
        # Idioms affirm, they do not negate: "not only", "no exceptions".
        for pattern, replacement in _IDIOMS:
            low = pattern.sub(replacement, low)
        stems = {_stem(w) for w in re.findall(r"[a-z]+", low)}
        shared = stems & premise_stems
        # A footnote exception often shares no predicate with the premise
        # ("Note: this rule applies except Rex"); anaphora is the tell.
        anaphoric = bool(_ANAPHORIC.search(low))
        if not shared and not anaphoric:
            continue
        # "This rule for teachers applies except Mia" is scoped to another
        # class: anaphora alone does not make it this premise's exception.
        scoped = _SCOPED_FOR.search(low)
        if scoped and not shared \
                and _stem(scoped.group(1)) not in premise_stems:
            continue
        both = len(shared) >= 2 or (anaphoric and bool(shared))
        if _EXCEPTION_SOURCE.search(low) and "except" not in premise.lower():
            violations.append(
                f"exception: buried in sentence {i}, outside the citation")
        elif _TEMPORAL_SCOPE.search(low) and (anaphoric or shared):
            violations.append(
                f"scope: sentence {i} limits the rule in time")
        elif universal and both and _RESTRICTION.search(low):
            violations.append(
                f"restriction: sentence {i} narrows what the premise asserts")
        elif universal and both and _MODAL_SOURCE.search(low) \
                and not premise_neg:
            violations.append(
                f"modality: sentence {i} hedges what the premise asserts")
        elif universal and both and _NEG_SOURCE.search(low) \
                and not premise_neg:
            violations.append(
                f"contradiction: sentence {i} negates what the premise asserts")
        elif universal and premise_neg and len(predicates) >= 2 \
                and predicates[0] in stems and predicates[-1] in stems \
                and not _NEG_SOURCE.search(low) \
                and re.search(rf"\b(is|are) (an? )?{predicates[-1]}s?\b", low) \
                and (re.search(r"\b(every|all|each)\b", low)
                     or re.search(rf"\bis an? {predicates[0]}s?\b", low)):
            # Symmetric hole: a positive assertion contradicting a negated
            # universal ("No doctor is patient" / "Rex is a doctor and
            # Rex is patient").
            violations.append(
                f"contradiction: sentence {i} asserts what the premise negates")
    return violations
