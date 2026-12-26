"""Edition-aware certificates: a verdict dies with the text it cited.

Queue item 4 from issue #1: successive editions of a regulation.
A certificate binds a verdict to (a) its formal premises, (b) the exact
cited sentence, and (c) every sentence that could bear on the verdict
in the document at certification time. When a new edition arrives:

- unchanged relevant text  -> certificate still valid (neutral edits to
  unrelated sentences, whitespace, case, trailing punctuation, sentence
  reordering and exact duplication included; the cited sentence is
  bound by its text, not its position);
- cited sentence changed or deleted, a ground fact about the verdict's
  subject changed, an exception/restriction added, removed or altered,
  or the premises no longer matching -> STALE, re-certify.

Relevance is scoped, not marker-only (adversarial round 2026-12-26:
marker-only relevance caught 3/16 decisive edits and passed 2/10
neutral ones). A sentence is relevant when it is the cited sentence,
mentions a constant from the premise/verdict (ground facts), mentions
two premise predicates (a restatement), mentions one premise predicate
together with a restriction/modal/temporal/definition marker, refers
to "the rule" together with such a marker, or carries a strong
exception marker (except/exempt/suspended/repealed/...) whatever its
scope. Weak markers in unrelated sentences ("No parking on Mondays")
no longer invalidate. Conservative by design: any doubt invalidates.
A stale certificate is an abstention with a reason, never a silently
carried-over verdict. Certificates from format v1 invalidate safely.
"""
import hashlib
import re

# Strong exception markers: relevant whatever the sentence is about,
# because their scope cannot be settled from the sentence alone.
_STRONG = re.compile(
    r"\b(except|excluding|exception|exempt\w*|unless|suspend\w*|"
    r"repeal\w*|revok\w*|waiv\w*|inapplicable|"
    r"does not apply|do not apply|not apply)\b", re.I)
# Weak markers: relevant only when scoped to a premise predicate or to
# "the rule" (restriction, modality, tense, definition, scope, time).
_WEAK = re.compile(
    r"\b(only|not|no|never|may|might|should|must|usually|often|"
    r"generally|sometimes|some|most|few|many|was|were|formerly|"
    r"previously|means|defined|scope|effect|next|until|before|after|"
    r"when|if|weekdays?|weekends?|old edition)\b", re.I)
_RULE = re.compile(r"\b(this|the) rule\b|\bapplies\b", re.I)
_CALL = re.compile(r"([a-z_][a-z0-9_]*)\(([^)]*)\)", re.I)
_VARIABLES = {"x", "y", "z", "u", "v", "w"}


def _norm(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u201c", '"') \
               .replace("\u201d", '"')
    return re.sub(r"\s+", " ", text.strip().lower()).strip(" .!;:,")


def _norm_premise(text: str) -> str:
    return re.sub(r"\s+", "", text.strip().lower()).strip(".")


def _fingerprint(text: str) -> str:
    return hashlib.sha256(_norm(text).encode()).hexdigest()[:16]


def _vocabulary(premise: str, verdict: str):
    """Predicate names and constants named by the premise/verdict."""
    predicates, constants = set(), set()
    for name, args in _CALL.findall(premise + " " + verdict):
        predicates.add(name.lower())
        for arg in args.split(","):
            arg = arg.strip().lower()
            if arg and arg not in _VARIABLES:
                constants.add(arg)
    return predicates, constants


def _mentions(tokens, word: str) -> bool:
    return any(t == word or t == word + "s" or t == word + "es"
               for t in tokens)


def _is_relevant(sentence: str, predicates, constants) -> bool:
    if _STRONG.search(sentence):
        return True
    tokens = re.findall(r"[a-z']+", sentence.lower())
    if any(_mentions(tokens, c) for c in constants):
        return True
    named = [p for p in predicates if _mentions(tokens, p)]
    if len(named) >= 2:
        return True
    if (named or _RULE.search(sentence)) and _WEAK.search(sentence):
        return True
    return False


def relevant_sentences(sentences, cited: int,
                       premise: str = "", verdict: str = "") -> list:
    """Cited sentence plus every verdict-bearing sentence, normalised."""
    predicates, constants = _vocabulary(premise, verdict)
    out = set()
    for i, s in enumerate(sentences):
        if i == cited or _is_relevant(s, predicates, constants):
            out.add(_norm(s))
    return sorted(out)


def certify(sentences, cited: int, premise: str, verdict: str) -> dict:
    if not (0 <= cited < len(sentences)):
        raise ValueError("cited index out of range")
    rel = relevant_sentences(sentences, cited, premise, verdict)
    return {
        "version": 2,
        "verdict": verdict,
        "premise": _norm_premise(premise),
        "cited_fingerprint": _fingerprint(sentences[cited]),
        "relevant_fingerprints": sorted(_fingerprint(s) for s in rel),
    }


def check(certificate: dict, sentences, cited: int, premise: str) -> list:
    """Return staleness reasons; empty list means still valid."""
    if certificate.get("version") != 2:
        return ["certificate format superseded; re-certify"]
    reasons = []
    if _norm_premise(premise) != certificate["premise"]:
        reasons.append("premise changed since certification")
    # The cited sentence is bound by its text, not its position: an
    # unrelated insertion before it (or a stale caller index) is neutral.
    found = [i for i, s in enumerate(sentences)
             if _fingerprint(s) == certificate["cited_fingerprint"]]
    if not found:
        reasons.append("cited sentence changed or deleted in new edition")
        return reasons
    now = sorted(_fingerprint(s) for s in relevant_sentences(
        sentences, found[0], premise, certificate.get("verdict", "")))
    if now != certificate["relevant_fingerprints"]:
        reasons.append("exception/restriction text changed in new edition")
    return reasons
