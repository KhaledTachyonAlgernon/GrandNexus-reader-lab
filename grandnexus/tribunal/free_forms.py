"""Extended free-form parser (laboratory): ordinary English formulations
of the same syllogistic content the canonical templates express.

Extracts formal premises, each cited to its source sentence, so the
Tribunal anchoring gate can certify or refuse every premise before the
finite-model solver's verdict is asserted. Constructions are anchored
regexes: near-miss hedged/weak/negated variants match nothing and the
system abstains rather than guessing. Author-informed coverage work,
not a blind rate; see lab_reports/2026-12-26-free-coverage-v2.md.
"""
import itertools
import re

_SYNONYMS = {"physician": "doctor"}


def canon(word):
    word = word.lower()
    if word.endswith("s") and len(word) > 2:
        word = word[:-1]
    return _SYNONYMS.get(word, word)


_RULES = [
    # (pattern, negated?) antecedent group 1, consequent group 2
    (r"every (\w+) is (?:an? )?(\w+)", False),
    (r"no (\w+) is (?:an? )?(\w+)", True),
    (r"anyone who is an? (\w+) is (\w+)", False),
    (r"whoever is an? (\w+) is (\w+)", False),
    (r"provided that someone is an? (\w+), that person is (\w+)", False),
    (r"if a person is an? (\w+), then that person is (\w+)", False),
    (r"the (\w+)s are all (\w+)", False),
    (r"being an? (\w+) means being (\w+)", False),
    (r"not a single (\w+) is (\w+)", True),
    (r"every person who is an? (\w+) is (\w+)", False),
    (r"each (\w+) is (?:an? )?(\w+)", False),
    (r"(\w+)s are (\w+) without exception", False),
]
_FACTS = [
    r"(\w+), who is an? (\w+), .+",
    r"it is (\w+) who is an? (\w+)",
    r"(\w+) is among the (\w+)s",
    r"(\w+), an? (\w+) by trade, is here",
    r"(\w+) works as an? (\w+)",
    r"(\w+) is one of the (\w+)s",
    r"(\w+), an? (\w+), is here",
    r"(\w+) is (not )?(?:an? )?(\w+)",
]


_NOT_NAMES = {"every", "the", "no", "anyone", "whoever", "provided",
              "if", "being", "not", "each", "she", "he", "it", "they",
              "is", "all", "some", "most", "only", "anyone"}


def _named_antecedents(sentences):
    """Capitalised person names in prior sentences, order preserved.
    A pronoun premise is extracted only for a UNIQUE antecedent;
    ambiguous coreference abstains (the gate re-checks independently)."""
    names = []
    for raw in sentences:
        for word in re.findall(r"[A-Z][a-z]+", raw):
            if word.lower() not in _NOT_NAMES and word.lower() not in names:
                names.append(word.lower())
    return names


def extract_premises(sentences):
    """[(cited_index, premise_string)] for every construction recognised.

    Compound sentences ("Rex is a doctor, and every doctor is patient")
    contribute one premise per conjunct, both cited to that sentence.
    """
    out = []
    for i, raw in enumerate(sentences):
        m = re.fullmatch(r"(?:she|he) is an? (\w+)\.?", raw.strip().lower())
        if m:
            names = _named_antecedents(sentences[:i])
            if len(names) == 1:
                out.append((i, f"{canon(m.group(1))}({names[0]})."))
            continue
        s = raw.strip().rstrip(".").lower()
        parts = [p.strip() for p in re.split(r", and | and ", s)]
        for part in parts:
            matched = False
            for pattern, neg in _RULES:
                m = re.fullmatch(pattern, part)
                if m:
                    sign = "not " if neg else ""
                    out.append((i, f"{canon(m.group(1))}(X) => "
                                   f"{sign}{canon(m.group(2))}(X)."))
                    matched = True
                    break
            if matched:
                continue
            for pattern in _FACTS:
                m = re.fullmatch(pattern, part)
                if m:
                    if len(m.groups()) == 3:  # is (not) a C
                        if m.group(1) in ("every", "no", "only", "some",
                                          "most", "the", "she", "he", "it",
                                          "they", "each"):
                            continue
                        sign = "not " if m.group(2) else ""
                        out.append((i, f"{sign}{canon(m.group(3))}"
                                       f"({m.group(1)})."))
                    else:
                        out.append((i, f"{canon(m.group(2))}"
                                       f"({m.group(1)})."))
                    break
    return out


def _parse_question(question):
    q = question.strip().rstrip("?").lower()
    m = re.fullmatch(r"is it true that (\w+) is (?:an? )?(\w+)", q)
    if m:
        return m.group(1), canon(m.group(2))
    m = re.fullmatch(r"is (\w+) (?:an? )?(\w+)", q)
    if m:
        return m.group(1), canon(m.group(2))
    return None


def solve(sentences, question):
    """Parser alone: yes/no only if the query holds/fails in all models
    of the extracted theory about the queried individual; else unknown.
    Returns (answer, premises)."""
    parsed = _parse_question(question)
    premises = extract_premises(sentences)
    if not parsed or not premises:
        return "unknown", premises
    name, query = parsed
    facts, rules = {}, []
    for _, premise in premises:
        m = re.fullmatch(r"(\w+)\(X\) => (not )?(\w+)\(X\)\.", premise)
        if m:
            rules.append((m.group(1), m.group(3), bool(m.group(2))))
            continue
        m = re.fullmatch(r"(not )?(\w+)\((\w+)\)\.", premise)
        if m and m.group(3) == name:
            facts[m.group(2)] = not m.group(1)
    predicates = sorted({query} | set(facts)
                        | {r[0] for r in rules} | {r[1] for r in rules})
    outcomes = set()
    for values in itertools.product([False, True], repeat=len(predicates)):
        a = dict(zip(predicates, values))
        if any(a[k] != v for k, v in facts.items()):
            continue
        if any(a[ant] and a[cons] == neg for ant, cons, neg in rules):
            continue
        outcomes.add(a[query])
    if outcomes == {True}:
        return "yes", premises
    if outcomes == {False}:
        return "no", premises
    return "unknown", premises


def certified(sentences, question):
    """Parser + Tribunal gate: assert only if every extracted premise is
    anchored in the document; any refusal abstains, no silent fallback."""
    from .anchoring import anchoring_violations_document
    answer, premises = solve(sentences, question)
    if answer not in ("yes", "no") or not premises:
        return "unknown"
    for idx, premise in premises:
        if anchoring_violations_document(sentences, idx, premise):
            return "unknown"
    return answer
