"""Edition-aware certificates: a verdict dies with the text it cited.

Queue item 4 from issue #1: successive editions of a regulation.
A certificate binds a verdict to (a) its formal premises, (b) the exact
cited sentence, and (c) every exception/restriction-bearing sentence in
the document at certification time. When a new edition arrives:

- unchanged relevant text  -> certificate still valid (neutral edits to
  unrelated sentences, whitespace and case changes included);
- cited sentence changed or deleted, an exception added, removed or
  altered, or the premises no longer matching -> STALE, re-certify.

Conservative by design: any doubt invalidates. A stale certificate is
an abstention with a reason, never a silently carried-over verdict.
"""
import hashlib
import re

_RELEVANT = re.compile(
    r"\b(except|excluding|unless|only|not|no|never|may|might|usually|"
    r"often|generally|was|were|formerly|previously|old edition|"
    r"does not apply|do not apply)\b", re.I)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower()).strip(" .")


def _fingerprint(text: str) -> str:
    return hashlib.sha256(_norm(text).encode()).hexdigest()[:16]


def relevant_sentences(sentences, cited: int) -> list:
    """Cited sentence plus every restriction-bearing sentence, normalised."""
    out = []
    for i, s in enumerate(sentences):
        if i == cited or _RELEVANT.search(s):
            out.append(_norm(s))
    return sorted(out)


def certify(sentences, cited: int, premise: str, verdict: str) -> dict:
    if not (0 <= cited < len(sentences)):
        raise ValueError("cited index out of range")
    rel = relevant_sentences(sentences, cited)
    return {
        "verdict": verdict,
        "premise": _norm(premise),
        "cited_fingerprint": _fingerprint(sentences[cited]),
        "relevant_fingerprints": sorted(_fingerprint(s) for s in rel),
    }


def check(certificate: dict, sentences, cited: int, premise: str) -> list:
    """Return staleness reasons; empty list means still valid."""
    reasons = []
    if _norm(premise) != certificate["premise"]:
        reasons.append("premise changed since certification")
    if not (0 <= cited < len(sentences)):
        reasons.append("cited sentence deleted in new edition")
        return reasons
    if _fingerprint(sentences[cited]) != certificate["cited_fingerprint"]:
        reasons.append("cited sentence changed in new edition")
    now = sorted(_fingerprint(s)
                 for s in relevant_sentences(sentences, cited))
    if now != certificate["relevant_fingerprints"]:
        reasons.append("exception/restriction text changed in new edition")
    return reasons
