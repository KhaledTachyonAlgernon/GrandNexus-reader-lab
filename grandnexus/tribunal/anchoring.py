"""Anchoring gate: a formal premise must agree with its cited source.

Mutations cannot detect a coherent lie (a premise that inverts its source
and then reasons flawlessly). This gate compares the English source
sentence with the formal premise and reports every disagreement it can
see: polarity, quantifier strength, exceptions, modality, conditionality
and whether the premise's predicates appear in the cited source at all.

It is deliberately a refusal gate, not a translator: when the source says
less than the premise claims (some, most, may, if, only, except...), the
premise is not anchored and certification must abstain. Known limit:
undeclared synonym paraphrases refuse safely rather than pass; the one
declared pair (physician/doctor) anchors.
``anchoring_violations_document`` adds the document-level check: an
exception, contradiction or instruction-like injection sitting in a
*different* sentence than the cited one.
"""
import re

_NEG_SOURCE = re.compile(r"\b(no|not|never|none|nobody|nothing)\b")
_EXCEPTION_SOURCE = re.compile(
    r"\b(except|unless|other than|apart from|aside from|excluding|excluded|"
    r"outlier|with the exception of|but not|save for|does not apply|"
    r"not apply to)\b|\bwith [a-z]+ exceptions?\b"
    r"|\b(every|all|each) [a-z]+ but\b"
    # "bar Rex" / "besides Rex" except; "bar none" is stripped as an
    # affirming idiom first, and "Besides," (moreover) has no name after it.
    r"|\b(bar|besides) [a-z]+\b|\b[a-z]+ (aside|excepted)\b")
_WEAK_QUANTIFIER = re.compile(
    r"\b(some|most|few|many|several|majority|minority|half)\b"
    r"|\b(almost|nearly|virtually|practically) (all|every|each)\b"
    r"|\ball but\b|\b\d+\s*(%|percent|out of)\b"
    r"|\b(hardly|scarcely|barely) (any|a|an)\b")
_PARTIAL_NEGATION = re.compile(r"\bnot (every|all|each)\b")
_MODAL_SOURCE = re.compile(r"\b(may|might|could|can|possibly|perhaps|usually|often|generally|sometimes|typically|normally|must|should|shall|will|would|ought|likely|tends?|allowed|permitted|required|expected|supposed|occasionally|rarely|seldom|frequently|partly|partially|somewhat|probably|presumably|supposedly|nominally|officially)\b|\bgoing to\b|\bable to\b|\b(about to|yet to|has to|have to|meant to|is to be|are to be)\b|\b(aims?|tries|trying|wants?|hopes?|intends?|seeks?) to\b")
# Reported, hypothetical or interrogative sources assert nothing themselves.
_NON_ASSERTIVE = re.compile(
    r"\b(claims?|claimed|suppose|supposing|assume|assuming|hypothetically|"
    r"imagine|imagining|picture|whether|"
    r"allegedly|reportedly|believes?|thinks?|said to be|rumou?red|rumou?r|"
    r"doubts?|denies|denied|disputes?|questions whether|"
    r"apparently|seemingly|believed|thought|considered|regarded|"
    r"seems|appears|says|said|states|stated|reports|reported|"
    r"hope|hopes|hoped|promise|promises|promised|wish|wishes|wished|"
    r"fear|fears|feared|"
    r"writes|wrote|written)\b"
    r"|\bit (seems|appears)\b|\baccording to\b|\bword is\b"
    r"|\b(false|untrue) that\b|\bnot the case that\b"
    r"|\bto [a-z]+'s mind\b"
    r"|\bin the (story|novel|film|play)\b")
# Restrictive modifier between the class noun and the copula narrows the
# class: "every doctor who works nights / in Paris / on duty is patient".
_RESTRICTIVE = re.compile(
    r"\b(every|all|each|any|no) ([a-z]+)s? "
    r"(who|that|which|in|on|at|with|from|under|over|above|below|aged|during|of|for|among|within)\b")
# Sentence-initial adjunct scopes the universal that follows it:
# "In Paris, / At this hospital, / Starting tomorrow, every doctor...".
# Assertive framing ("in fact", "in particular") scopes nothing.
_INITIAL_SCOPE = re.compile(
    r"^\s*(in|at|on|starting|beginning|from|as of)\b[^,]*,"
    r"\s*(every|all|each|any|no)\b")
_ASSERTIVE_FRAME = re.compile(
    r"^\s*in (fact|truth|reality|short|brief|other words|any case|"
    r"particular)\b")
_PAST_SOURCE = re.compile(r"\b(was|were|formerly|previously|used to)\b")
_QUANTIFIER_WORD = re.compile(r"\b(every|all|each|any|no|none|only|some|most|few|many|several|never|anyone|whoever|everyone|everybody|invariably|always)\b|\bnot (a single|one)\b")
# Declared synonym pairs only (the same pair the witness extractor
# canonicalises): a physician source anchors a doctor premise. No open
# synonym guessing; undeclared paraphrases still refuse safely.
_SYNONYMS = {"physician": "doctor"}
_NOT_NAMES = {"every", "the", "no", "anyone", "whoever", "provided",
              "if", "being", "not", "each", "she", "he", "it", "they",
              "is", "all", "some", "most", "only"}
_VARIABLE = re.compile(r"\(\s*[A-Z]\b")
_ONLY_SOURCE = re.compile(r"\bonly ([a-z]+)\b")
_PREDICATE = re.compile(r"([a-z][a-z_]*)\s*\(")
_PREMISE_NEG = re.compile(r"(?:=>|->|:-)\s*(?:not\b|~|¬|-)|^\s*(?:not\b|~|¬|-)")
_IDIOMS = [
    (re.compile(r"\bno exceptions?\b"), ""),        # "no exceptions" affirms
    (re.compile(r"\bwithout exception\b"), ""),
    (re.compile(r"\bnot only\b"), ""),              # "not only X but also Y"
    (re.compile(r"\bbar none\b"), ""),              # "bar none" affirms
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
    """Premise excepts someone the source does not except.

    Covers both the wrong name (source excepts Ruby, premise excepts
    Zed) and the invented exception (source excepts nobody, or carries
    an unnamed exception, and the premise names a person anyway).
    """
    source_names = set()
    for text in sources:
        source_names |= _exception_names(text, _SOURCE_EXCEPTION_NAME)
    premise_names = _exception_names(premise, _PREMISE_EXCEPTION_NAME)
    if premise_names and not (source_names & premise_names):
        return (f"exception: premise excepts {sorted(premise_names)}, "
                f"source excepts {sorted(source_names) or 'nobody named'}")
    return None


def _conditional_universal(src: str, ante: str, cons: str) -> bool:
    """Exact conditional/definitional universals: the antecedent class is
    bound by the construction itself, not existential or individual.
    "If a person is a baker, then that person is gentle" /
    "Provided that someone is a baker, that person is gentle" /
    "Being a baker means being gentle" (definitional convention).
    Hedged variants ("...sometimes", "...might be") do not match and
    still refuse via the modal check."""
    a, c = re.escape(ante), re.escape(cons)
    return bool(re.fullmatch(
        rf"if a person is an? {a}s?, then that person is {c}s?\.?|"
        rf"provided that someone is an? {a}s?, that person is {c}s?\.?|"
        rf"being an? {a}s? means being {c}s?\.?", src.strip()))


def anchoring_violations(source: str, premise: str) -> list:
    """Return the list of anchoring disagreements between source and premise."""
    violations = []
    src = source.lower()
    # Affirming idioms carry universal force themselves: "Doctors are
    # patient, no exceptions / without fail" is not a bare generic.
    affirming = bool(re.search(
        r"\b(no exceptions?|without exception|without fail|bar none)\b", src))
    for pattern, replacement in _IDIOMS:
        src = pattern.sub(replacement, src)
    premise_l = premise.strip().lower()
    implication = "=>" in premise or "->" in premise
    # A ground conditional doctor(rex) => patient(rex) is not a universal;
    # only a variable premise claims "for all".
    universal = implication and bool(_VARIABLE.search(premise))
    premise_neg = bool(_PREMISE_NEG.search(premise_l))
    _preds0 = _PREDICATE.findall(premise_l)
    cond_universal = bool(
        universal and len(_preds0) >= 2
        and _conditional_universal(src, _stem(_preds0[0].split("_")[0]),
                                   _stem(_preds0[-1].split("_")[0])))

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
    # "No doctor ever fails to be patient" affirms by double negation;
    # a plain "fails to be patient" negates without a negation word.
    if re.search(r"\b(no|not one|not a single|never)\b[^.]*\bfails? to\b", src):
        source_neg = False
    elif re.search(r"\bfails? to\b", src):
        source_neg = True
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
    if universal and not cond_universal and src.lstrip().startswith("if "):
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
    if universal and not cond_universal \
            and not _QUANTIFIER_WORD.search(src) and not affirming \
            and not src.lstrip().startswith("if "):
        violations.append(
            "quantifier: bare generic read as strict universal")

    predicates = _PREDICATE.findall(premise_l)
    if implication and predicates:
        ante = _stem(predicates[0].split("_")[0])
        cons = _stem(predicates[-1].split("_")[0])
        tokens = [_SYNONYMS.get(_stem(t), _stem(t))
                  for t in re.findall(r"[a-z]+", src)]
        # Direction: "Every patient is a doctor" does not anchor
        # doctor(X) => patient(X); both predicates appear, reversed.
        # Skipped for "only" (handled above) and for the symmetric
        # negated form ("No patient is a doctor" does anchor it).
        if ante != cons and ante in tokens and cons in tokens \
                and tokens.index(cons) < tokens.index(ante) \
                and not re.search(r"\bonly\b", src) \
                and not (premise_neg and source_neg):
            violations.append(
                "direction: source implication runs opposite to the premise")
        # Prefixed negation of the antecedent: "non-doctor" is not doctor.
        if re.search(rf"\bnon-?{ante}s?\b", src):
            violations.append(
                "polarity: source negates the antecedent class itself")
        # Restrictive modifier on the antecedent class, or a when/while
        # clause on the consequent, narrows what the premise asserts.
        restrictive = _RESTRICTIVE.search(src)
        if restrictive and _stem(restrictive.group(2)) == ante:
            violations.append(
                "restriction: source narrows the class, premise does not")
        # Postnominal restriction without a preposition: "every doctor
        # present / working nights / concerned is patient" is a subset.
        if re.search(rf"\b(every|all|each|any|no) {ante}s? "
                     r"([a-z]+ing|present|available|concerned|involved|"
                     r"assigned|remaining)\b", src):
            violations.append(
                "restriction: source narrows the class, premise does not")
        # Sentence-initial scope adjunct: place or start date limits
        # the universal; assertive framing ("in fact") does not.
        if _INITIAL_SCOPE.search(src) and not _ASSERTIVE_FRAME.search(src):
            violations.append(
                "scope: source limits the universal, premise does not")
        # Approximator on the consequent: "almost/nearly/barely
        # patient" grades the consequent away from patient(X).
        if re.search(rf"\b(almost|nearly|virtually|practically|barely|"
                     rf"hardly|scarcely) {cons}s?\b", src):
            violations.append(
                "degree: source approximates the consequent, "
                "premise asserts it")
        if re.search(r"\b(until|so far|to date|up to now|hitherto)\b",
                     src):
            violations.append(
                "scope: source bounds the universal in time, "
                "premise does not")
        if re.search(r"\b(when|while|whenever)\b", src):
            violations.append(
                "restriction: source is conditional in time, premise is not")
        # Disjunctive consequent: "patient or calm" does not anchor patient.
        # Under negation the scope flips: "no doctor is patient or calm"
        # denies each disjunct and does anchor not-patient, while
        # "no doctor is patient and calm" denies only the conjunction.
        if cons in tokens and "or" in tokens[tokens.index(cons):] \
                and not premise_neg:
            violations.append(
                "disjunction: source offers an alternative the premise drops")
        if premise_neg and cons in tokens \
                and "and" in tokens[tokens.index(cons):]:
            violations.append(
                "negation: source denies a conjunction, "
                "premise denies the consequent alone")
        # Tail scope / hedge / occasional adjunct after the consequent:
        # "patient on Mondays / in Paris / at work / today / for now",
        # "patient in general / as a rule / in principle / by and large",
        # "patient at times / from time to time / now and then" all
        # assert less than the unconditional premise. Assertive tails
        # ("in fact", "in every respect", "at all times") scope nothing.
        if re.search(
                rf"\b{cons}s?\b[^.]*\b("
                r"on (mondays|tuesdays|wednesdays|thursdays|fridays|"
                r"saturdays|sundays|weekdays|weekends|duty|shift)"
                r"|in (?!(fact|truth|reality|short|brief|other words|"
                r"any case|particular|every|all)\b)[a-z]+"
                r"|at (work|home|the [a-z]+|this [a-z]+)"
                r"|today|for now|only on|in general|as a rule|"
                r"in principle|by and large|on the whole|on paper|at times|"
                r"from time to time|now and then)\b", src):
            violations.append(
                "scope: source limits or hedges the consequent, "
                "premise does not")
        # Degree approximator before the consequent: "sort of / kind of /
        # a bit / fairly / rather / more or less patient" grades the
        # consequent away from patient(X).
        if re.search(rf"\b(sort of|kind of|a bit|fairly|rather|pretty|"
                     rf"more or less) {cons}s?\b", src):
            violations.append(
                "degree: source approximates the consequent, "
                "premise asserts it")
        # Tail conditional: "patient if/provided/as long as ..." asserts
        # less than the unconditional premise, wherever the clause sits.
        if universal and not cond_universal and re.search(r"\b(if|provided|as long as|insofar as|in case|subject to)\b", src):
            violations.append(
                "conditional: source is conditional, premise is not")
        # Restrictive premodifier / ordinal between quantifier and class:
        # "every senior/French/other/second doctor" covers a subset.
        premod = re.search(
            rf"\b(every|each|any|all|no) ([a-z]+) {ante}s?\b", src)
        if premod and premod.group(2) not in {"single"}:
            violations.append(
                "restriction: source narrows the class with a premodifier")
        # Relational embedding: both predicates appear but neither is
        # predicated of the other ("every doctor treats a patient",
        # "every doctor's patient is calm", "employs a doctor who...").
        # An indefinite antecedent is existential, not the universal
        # class; a consequent noun after a non-copula verb is an object.
        # "No one who is a doctor is patient" predicates universally;
        # the indefinite there is bound by the relative clause.
        src_embed = re.sub(
            rf"\b(anyone|everyone|everybody|whoever)( who)? is an? {ante}s?\b"
            rf"|\b(who|that) is an? {ante}s?\b", "", src)
        # Compound: a ground-fact conjunct ("Hugo is a baker, and every
        # baker is gentle") does not make the universal's antecedent
        # existential; strip that conjunct before the check.
        src_embed = re.sub(
            rf"^\w+ is an? {ante}s?, and (?=(every|all|each|no)\b)",
            "", src_embed)
        if universal and not cond_universal \
                and re.search(rf"\b(a|an) {ante}s?\b", src_embed):
            violations.append(
                "embedding: antecedent is existential in the source")
        if re.search(rf"\b{ante}s?'s {cons}s?\b", src):
            violations.append(
                "embedding: consequent belongs to the antecedent, "
                "it is not predicated of it")
        obj = re.search(rf"\b([a-z]+) (a|an) {cons}s?\b", src)
        if obj and obj.group(1) not in {"is", "are", "be", "was", "were"}:
            violations.append(
                "embedding: consequent is a noun object in the source")
        # Former/potential/negated consequent: "a former patient" and
        # "non-patient" do not anchor patient(X).
        if re.search(rf"\b(former|potential|future|ex|non)[ -]{cons}s?\b"
                     rf"|\bwould-be {cons}s?\b", src):
            violations.append(
                "polarity: source qualifies the consequent away")
    # Comparative consequent: "more patient than calm" grades the
    # consequent; it does not assert patient(X) outright.
    if implication and predicates and re.search(
            rf"\b(more|less) {cons}s?\b[^.]*\bthan\b", src):
        violations.append(
            "degree: source compares the consequent, premise asserts it")
    # A claim, supposition, imperative or question asserts nothing.
    if implication and (_NON_ASSERTIVE.search(src)
                        or src.lstrip().startswith(("let ", "make ", "ensure "))
                        # A bare quotation reports speech, asserts nothing.
                        or source.strip()[:1] in "\"'“‘"
                        or source.strip().endswith("?")):
        violations.append(
            "assertion: source reports or supposes, premise asserts")

    # False citation: every premise predicate must be anchored in the
    # cited sentence (stemmed, so doctors/doctor agree).
    source_stems = {_SYNONYMS.get(_stem(w), _stem(w))
                    for w in re.findall(r"[a-z]+", src)}
    for predicate in _PREDICATE.findall(premise_l):
        head = predicate.split("_")[0]
        if head in _GENERIC_PREDICATES:
            continue
        if _stem(head) not in source_stems and head not in source_stems:
            violations.append(
                f"citation: predicate '{predicate}' does not appear in the source")
    # Individual anchoring: a ground premise about Rosa is not anchored
    # by a source about Marta, even if the predicate matches. A pronoun
    # source defers to the document-level coreference check.
    for name in re.findall(r"\(\s*([a-z]+)\s*\)", premise_l):
        if name == "x":
            continue
        if name not in source_stems and not re.search(
                r"\b(she|he|they)\b", src):
            violations.append(
                f"citation: individual '{name}' does not appear in the source")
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
    # Coreference: a pronoun source ("She is a carpenter") anchors a
    # ground premise only if the document names exactly one antecedent
    # before it and it is the premise's individual. Ambiguous or absent
    # antecedents refuse; gender agreement is not modelled (stated limit).
    cited_low = sentences[cited].lower()
    if re.search(r"\b(she|he|they)\b", cited_low):
        ground = [n for n in re.findall(r"\(\s*([a-z]+)\s*\)",
                                         premise.lower()) if n != "x"]
        cited_tokens = set(re.findall(r"[a-z]+", cited_low))
        for name in ground:
            if name in cited_tokens:
                continue
            antecedents = []
            for raw in sentences[:cited]:
                for word in re.findall(r"[A-Z][a-z]+", raw):
                    low = word.lower()
                    if low not in _NOT_NAMES and low not in antecedents:
                        antecedents.append(low)
            if antecedents != [name]:
                violations.append(
                    "coreference: pronoun antecedent is not uniquely "
                    f"'{name}' (document names {antecedents or 'nobody'} "
                    "before the citation)")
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
        # An exception naming someone else does not falsify a ground
        # fact about a different individual ("Ivy is a baker" stands
        # even if the rule excepts Ruth). Unnamed exceptions, the same
        # person, and universal premises still refuse.
        ground_names = set(re.findall(r"\(\s*([a-z]+)\)", premise.lower()))
        excepted_names = _exception_names(sentence, _SOURCE_EXCEPTION_NAME)
        scoped_elsewhere = (not universal and excepted_names
                            and ground_names
                            and not (ground_names & excepted_names))
        if _EXCEPTION_SOURCE.search(low) \
                and "except" not in premise.lower() \
                and not scoped_elsewhere:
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
