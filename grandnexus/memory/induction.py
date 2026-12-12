"""
Induction of untold general statements from told cases (logbook 142, track H). Core module, kept apart from the strict
channel: a hypothesis is never given to the reference engine and never changes a strict verdict.

A case is a person with the kinds it is told ("X is a swimmer.") and the qualities it is told with their polarity
("X is calm." / "X is not calm."). For each (kind r, quality a):
    support  = people told r and told a          counter = people told r and told "not a"
"Every r is a" is a hypothesis when support >= MIN_CASES, support > counter and the Wilson lower bound at 95% of
support / (support + counter) >= T; "No r is a" the same with the roles of support and counter exchanged.
A conjecture on a person Z for quality a: the polarity of the hypotheses on a for the kinds Z is told, when they agree.
"""
from __future__ import annotations

import math
from collections import defaultdict

MIN_CASES = 3
Z95 = 1.959963984540054


def wilson_lower(k: int, n: int, z: float = Z95) -> float:
    if n == 0:
        return 0.0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def induce(cases: dict, threshold: float, min_cases: int = MIN_CASES) -> list:
    """cases: person -> (set of kinds, {quality: True / False}). Returns hypotheses
    [{"kind", "quality", "polarity" (True: every, False: no), "support", "counter", "people", "score"}], sorted."""
    pos, neg = defaultdict(list), defaultdict(list)
    for person, (kinds, quals) in cases.items():
        for r in kinds:
            for a, v in quals.items():
                if a in kinds:
                    continue
                (pos if v else neg)[(r, a)].append(person)
    out = []
    for key in set(pos) | set(neg):
        for pol, yes, no in ((True, pos[key], neg[key]), (False, neg[key], pos[key])):
            s, c = len(yes), len(no)
            score = wilson_lower(s, s + c)
            if s >= min_cases and s > c and score >= threshold:
                out.append({"kind": key[0], "quality": key[1], "polarity": pol, "support": s, "counter": c,
                            "people": sorted(yes), "counter_people": sorted(no), "score": round(score, 4)})
    out.sort(key=lambda h: (-h["score"], h["kind"], h["quality"]))
    return out


def conjecture(hyps: list, kinds: set, quality: str):
    """(polarity, the hypotheses used) for a person told these kinds, or (None, []) when none applies or they disagree."""
    used = [h for h in hyps if h["kind"] in kinds and h["quality"] == quality]
    pols = {h["polarity"] for h in used}
    return (pols.pop(), used) if len(pols) == 1 else (None, [])


def _key_hypothesis(seq: list, kind: str, quality: str, threshold: float, min_cases: int):
    hs = induce({p: ({kind}, {quality: v}) for p, v in seq}, threshold, min_cases)
    return hs[0] if hs else None


def held_counts(seq: list, kind: str, quality: str, polarity: bool) -> dict:
    """Logbook 192: the counts of a HELD hypothesis on its epoch, for its own polarity only (its sign never changes
    here; support, counter and score may fall below the adoption threshold until 3 contradictions in a row retire it)."""
    yes = [p for p, v in seq if v == polarity]
    no = [p for p, v in seq if v != polarity]
    return {"kind": kind, "quality": quality, "polarity": polarity, "support": len(yes), "counter": len(no),
            "people": sorted(yes), "counter_people": sorted(no), "score": round(wilson_lower(len(yes), len(yes) + len(no)), 4)}


def induce_revising(kinds: dict, ordered: list, threshold: float, min_cases: int = MIN_CASES) -> list:
    """Logbook 187-189 (sandbox, opt-in): the induction above applied, for each (kind r, quality a), to the cases of
    the current EPOCH, in the order their quality was told. While a hypothesis is held, a case that agrees with it
    clears any doubt; min_cases contradictions IN A ROW retire it into "revised" (with the people that caused it) and
    open a new epoch at the first case of the run. kinds: person -> set of kinds; ordered: [(person, quality, polarity)]
    in the order told. Same fields as induce(), plus "revised" and "hesitating" (the current run of contradictions).
    A revised hypothesis is a conjecture like any other: it never reaches the strict engine.
    Logbook 192 (Dot's counter-example): once adopted, the held hypothesis keeps its sign until it is retired; only its
    counts follow the epoch (held_counts). Before n°192 it was refreshed with induce(), which could return the opposite
    sign silently."""
    seqs: dict = defaultdict(list)
    for person, a, v in ordered:
        for r in kinds.get(person, ()):
            if a not in kinds.get(person, ()):
                seqs[(r, a)].append((person, v))
    out = []
    for (r, a), seq in seqs.items():
        epoch, held, run, hist = 0, None, [], []
        for i, (p, v) in enumerate(seq):
            if held is None:
                held = _key_hypothesis(seq[epoch:i + 1], r, a, threshold, min_cases)
                continue
            if v == held["polarity"]:
                run = []
                held = held_counts(seq[epoch:i + 1], r, a, held["polarity"])     # n°192: the sign holds
                continue
            run.append(p)
            if len(run) < min_cases:
                held = held_counts(seq[epoch:i + 1], r, a, held["polarity"])     # n°192: the sign holds
                continue
            hist.append({"kind": r, "quality": a, "polarity": held["polarity"], "support": held["support"],
                         "counter": held["counter"], "because_of": list(run)})
            epoch, run = i + 1 - len(run), []
            held = _key_hypothesis(seq[epoch:i + 1], r, a, threshold, min_cases)
        if held is not None:
            out.append(dict(held, revised=hist, hesitating=list(run)))
    out.sort(key=lambda h: (-h["score"], h["kind"], h["quality"]))
    return out
