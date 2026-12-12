"""
Typed, oriented two-relation path mining (logbook 199, sandbox). Experimental: not wired into any profile.

Idea taken from the 2025 module grandnexus/graph/pattern_mining.py (frequent subgraphs), rewritten in a form that keeps
what its signatures lose (Dot's review, 2026-12-12): the type of each link, its orientation, and the order of the two
links; and that counts each pair of people once.

A link is (verb, orientation): forward reads "x verb y", inverse reads "y verb x". A body is (r1, d1, r2, d2):
x -(r1, d1)- y -(r2, d2)- z with y not in {x, z} and x != z. For a target verb T:
    support = DISTINCT ordered pairs (x, z) carrying the body and told "x T z"
    counter = DISTINCT ordered pairs (x, z) carrying the body and not told "x T z"
A pair joined by several intermediates counts once. A rule "body => x T z" is proposed when support >= min_support and
the Wilson 95% lower bound of support / (support + counter) >= threshold (track H's convention).

Everything here reads told facts and returns hypotheses and conjectures. Nothing is told back to a memory, nothing is
given to the strict engine.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import product
from typing import Dict, Iterable, List, Optional, Set, Tuple

from grandnexus.memory.induction import wilson_lower

FWD, INV = "forward", "inverse"
Fact = Tuple[str, str, str]                     # (verb, subject, object)


class LinkIndex:
    """Plain neighbour index: (verb, orientation) -> person -> set of persons."""

    def __init__(self, facts: Iterable[Fact]) -> None:
        self.nbr: Dict[Tuple[str, str], Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
        self.facts: Set[Fact] = set()
        self.people: Set[str] = set()
        for v, a, b in facts:
            self.facts.add((v, a, b))
            self.nbr[(v, FWD)][a].add(b)
            self.nbr[(v, INV)][b].add(a)
            self.people.update((a, b))

    def verbs(self) -> Set[str]:
        return {v for v, _a, _b in self.facts}

    def step(self, x: str, verb: str, d: str) -> Set[str]:
        return self.nbr[(verb, d)].get(x, set())


class GraphEngineIndex:
    """The same neighbour index read from the 2025 InMemoryGraphEngine (typed edges, get_node_neighbors with a
    direction). Used only to check that it gives the same supports (logbook 199, 2025 code (b))."""

    def __init__(self, facts: Iterable[Fact]) -> None:
        from grandnexus.graph.graph_engine import InMemoryGraphEngine
        self.g = InMemoryGraphEngine(use_networkx=False)
        self.facts = set(facts)
        self.people: Set[str] = set()
        for v, a, b in sorted(self.facts):
            for p in (a, b):
                if p not in self.people:
                    self.g.add_node(node_id=p, label="Person")
                    self.people.add(p)
            self.g.add_edge(a, b, v)

    def verbs(self) -> Set[str]:
        return {v for v, _a, _b in self.facts}

    def step(self, x: str, verb: str, d: str) -> Set[str]:
        direction = "outgoing" if d == FWD else "incoming"
        return {n for n, _e, _t in self.g.get_node_neighbors(x, edge_types=[verb], direction=direction)}


def body_pairs(idx, body: Tuple[str, str, str, str]) -> Set[Tuple[str, str]]:
    """Distinct ordered pairs (x, z), x != z, joined by at least one intermediate y not in {x, z}."""
    r1, d1, r2, d2 = body
    out = set()
    for x in idx.people:
        for y in idx.step(x, r1, d1):
            if y == x:
                continue
            for z in idx.step(y, r2, d2):
                if z != x and z != y:
                    out.add((x, z))
    return out


def link_pairs(idx, verb: str, d: str) -> Set[Tuple[str, str]]:
    """Single-link control: x T z predicted when "x verb z" (forward) or "z verb x" (inverse) is told."""
    return {(x, z) for x in idx.people for z in idx.step(x, verb, d) if z != x}


def target_pairs(facts: Iterable[Fact], target: str) -> Set[Tuple[str, str]]:
    return {(a, b) for v, a, b in facts if v == target and a != b}


def all_bodies(verbs: Iterable[str]) -> List[Tuple[str, str, str, str]]:
    vs = sorted(verbs)
    return [(r1, d1, r2, d2) for r1, d1, r2, d2 in product(vs, (FWD, INV), vs, (FWD, INV))]


def count(worlds: List[Tuple[object, Set[Tuple[str, str]]]], body) -> Tuple[int, int]:
    """worlds: [(index, told target pairs)]; returns (support, counter) summed over the worlds (pairs within a world)."""
    s = c = 0
    for idx, gold in worlds:
        bp = body_pairs(idx, body)
        s += len(bp & gold)
        c += len(bp - gold)
    return s, c


def mine(worlds, target: str, min_support: int = 5, threshold: float = 0.3) -> List[dict]:
    """Every body over the told non-target verbs, with its distinct support and counter; sorted best first.
    Each row: body, support, counter, score (Wilson lower bound), proposed (bool)."""
    verbs = set().union(*(idx.verbs() for idx, _g in worlds)) - {target}
    rows = []
    for body in all_bodies(verbs):
        s, c = count(worlds, body)
        score = wilson_lower(s, s + c)
        rows.append({"body": body, "support": s, "counter": c, "score": score,
                     "proposed": s >= min_support and score >= threshold})
    rows.sort(key=lambda r: (-r["score"], -r["support"], r["body"]))
    return rows


def describe(body, target: str) -> str:
    r1, d1, r2, d2 = body
    a = f"x {r1} y" if d1 == FWD else f"y {r1} x"
    b = f"y {r2} z" if d2 == FWD else f"z {r2} y"
    return f"{a}, {b} => x {target} z"


def f1(pred: Set, gold: Set) -> Tuple[float, float, float]:
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r


def conjectures(idx, body, target: str) -> List[dict]:
    """The rule's predictions on a memory: conjectures only, with the intermediates that support each one."""
    r1, d1, r2, d2 = body
    out = []
    for x, z in sorted(body_pairs(idx, body)):
        via = sorted(y for y in idx.step(x, r1, d1) if y not in (x, z) and z in idx.step(y, r2, d2))
        out.append({"conjecture": (target, x, z), "via": via})
    return out
