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


def count(worlds: List[Tuple[object, Set[Tuple[str, str]]]], body, skip=frozenset()) -> Tuple[int, int]:
    """worlds: [(index, told target pairs)]; returns (support, counter) summed over the worlds (pairs within a world).
    skip (logbook 223): pairs counted neither as support nor as counter (an asked pair whose link is not observed)."""
    s = c = 0
    for idx, gold in worlds:
        bp = body_pairs(idx, body) - set(skip)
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


# ---------------------------------------------------------------- context (logbook 205, sandbox)
ROLES = ("x", "y", "z")


def wilson_upper(k: int, n: int) -> float:
    return 1.0 if n == 0 else 1.0 - wilson_lower(n - k, n)


def body_pairs_via(idx, body) -> Dict[Tuple[str, str], Set[str]]:
    """Distinct pairs carrying the body, each with its intermediates."""
    r1, d1, r2, d2 = body
    out: Dict[Tuple[str, str], Set[str]] = defaultdict(set)
    for x in idx.people:
        for y in idx.step(x, r1, d1):
            if y == x:
                continue
            for z in idx.step(y, r2, d2):
                if z != x and z != y:
                    out[(x, z)].add(y)
    return out


def in_scope(scope, x: str, z: str, ys: Set[str], kinds: Dict[str, str]) -> bool:
    if scope == "all":
        return True
    role, value = scope
    if role == "x":
        return kinds.get(x) == value
    if role == "z":
        return kinds.get(z) == value
    return any(kinds.get(y) == value for y in ys)


def scope_table(worlds, kinds_list, body, values) -> list:
    """worlds: [(index, told target pairs)]; kinds_list: [{person: kind}]; one row per scope."""
    scopes = ["all"] + [(r, v) for r in ROLES for v in values]
    bps = [body_pairs_via(idx, body) for idx, _g in worlds]
    rows = []
    for sc in scopes:
        s = c = 0
        for (idx, gold), kinds, bp in zip(worlds, kinds_list, bps):
            for (x, z), ys in bp.items():
                if in_scope(sc, x, z, ys, kinds):
                    if (x, z) in gold:
                        s += 1
                    else:
                        c += 1
        rows.append({"scope": sc, "support": s, "counter": c, "lower": wilson_lower(s, s + c), "upper": wilson_upper(s, s + c)})
    return rows


def contextual(worlds, kinds_list, target: str, min_support: int = 5, threshold: float = 0.3, min_excl: int = 20) -> Optional[dict]:
    """Learn where a body applies: the best body over all scopes; proposed scopes (support >= min_support, Wilson lower
    >= threshold) and excluded scopes (support + counter >= min_excl, Wilson upper < threshold). None: nothing proposed."""
    values = sorted({k for ks in kinds_list for k in ks.values()})
    verbs = set().union(*(idx.verbs() for idx, _g in worlds)) - {target}
    best = None
    for body in all_bodies(verbs):
        s, c = count(worlds, body)
        if s < min_support:
            continue
        table = scope_table(worlds, kinds_list, body, values)
        prop = [r for r in table if r["support"] >= min_support and r["lower"] >= threshold]
        if not prop:
            continue
        key = (max(r["lower"] for r in prop), s)
        if best is None or key > best[0]:
            best = (key, body, table)
    if best is None:
        return None
    _k, body, table = best
    for r in table:
        r["proposed"] = r["support"] >= min_support and r["lower"] >= threshold
        r["excluded"] = r["support"] + r["counter"] >= min_excl and r["upper"] < threshold
    return {"body": body, "target": target, "table": table,
            "proposed": [r["scope"] for r in table if r["proposed"]], "excluded": [r["scope"] for r in table if r["excluded"]]}


def contextual_conjectures(idx, kinds: Dict[str, str], rule: Optional[dict]) -> Dict[Tuple[str, str], dict]:
    """Pairs conjectured by a contextual rule, each with its reasons; pairs carrying the body but held back are returned
    with conjecture False and the excluded scope that stops them (for the explanation)."""
    out = {}
    if rule is None:
        return out
    for (x, z), ys in body_pairs_via(idx, rule["body"]).items():
        inside = [sc for sc in rule["proposed"] if in_scope(sc, x, z, ys, kinds)]
        stops = [sc for sc in rule["excluded"] if in_scope(sc, x, z, ys, kinds)]
        out[(x, z)] = {"conjecture": bool(inside) and not stops, "via": sorted(ys), "inside": inside, "stopped_by": stops}
    return out


# ---------------------------------------------------------------- context bearer (logbook 207, sandbox)
def bearer_values(role: str, attr: str, x: str, z: str, ys: Set[str], attrs: Dict[str, Dict[str, str]]) -> Set[Optional[str]]:
    """The values of the bearer(s) of a pair: one value for x or z, the values of all intermediates for y (None = unknown)."""
    people = [x] if role == "x" else [z] if role == "z" else sorted(ys)
    return {attrs.get(p, {}).get(attr) for p in people}


def bearer_table(worlds, attrs_list, body, candidates, skip=frozenset()) -> Dict[tuple, dict]:
    """Per candidate (role, attr): per value, pure support / counter (pairs whose bearers all have that value) and the
    'at least one' counts; plus the number of mixed pairs. Logbook 207: only pure pairs attribute a scope."""
    bps = [body_pairs_via(idx, body) for idx, _g in worlds]
    out = {}
    for role, attr in candidates:
        vals: Dict[Optional[str], dict] = defaultdict(lambda: {"pure_s": 0, "pure_c": 0, "any_s": 0, "any_c": 0})
        mixed = {"s": 0, "c": 0}
        for (idx, gold), attrs, bp in zip(worlds, attrs_list, bps):
            for (x, z), ys in bp.items():
                if (x, z) in skip:                                # logbook 223: not observed, not counted
                    continue
                V = bearer_values(role, attr, x, z, ys, attrs)
                pos = (x, z) in gold
                for v in V:
                    vals[v]["any_s" if pos else "any_c"] += 1
                if len(V) == 1:
                    vals[next(iter(V))]["pure_s" if pos else "pure_c"] += 1
                else:
                    mixed["s" if pos else "c"] += 1
        for v, d in vals.items():
            n = d["pure_s"] + d["pure_c"]
            d["lower"], d["upper"] = wilson_lower(d["pure_s"], n), wilson_upper(d["pure_s"], n)
        out[(role, attr)] = {"values": dict(vals), "mixed": mixed}
    return out


def bearer_learn(worlds, attrs_list, target: str, roles=("x", "y", "z"), min_support: int = 5, threshold: float = 0.3,
                 min_excl: int = 20, skip=frozenset()) -> Optional[dict]:
    """Best body (best lower bound over 'all' and every pure scope), then the bearer: the candidate with one proposed
    and one excluded value and the largest separation. None: nothing proposed."""
    attrs_names = sorted({a for at in attrs_list for d in at.values() for a in d})
    cands = [(r, a) for r in roles for a in attrs_names]
    verbs = set().union(*(idx.verbs() for idx, _g in worlds)) - {target}
    best = None
    for body in all_bodies(verbs):
        s, c = count(worlds, body, skip)
        if s < min_support:
            continue
        lows = [wilson_lower(s, s + c)] if wilson_lower(s, s + c) >= threshold else []
        table = bearer_table(worlds, attrs_list, body, cands, skip)
        for cd in table.values():
            for v, d in cd["values"].items():
                if v is not None and d["pure_s"] >= min_support and d["lower"] >= threshold:
                    lows.append(d["lower"])
        if lows and (best is None or (max(lows), s) > best[0]):
            best = ((max(lows), s), body, table, s, c)
    if best is None:
        return None
    _k, body, table, s, c = best
    choice, sep = None, 0.0
    for cand, cd in table.items():
        prop = [(v, d) for v, d in cd["values"].items() if v is not None and d["pure_s"] >= min_support and d["lower"] >= threshold]
        excl = [(v, d) for v, d in cd["values"].items() if v is not None and d["pure_s"] + d["pure_c"] >= min_excl and d["upper"] < threshold]
        for vp, dp in prop:
            for ve, de in excl:
                if dp["lower"] - de["upper"] > sep:
                    choice, sep = (cand, vp, ve), dp["lower"] - de["upper"]
    rule = {"body": body, "target": target, "support": s, "counter": c, "table": table, "separation": round(sep, 4)}
    if choice:
        (role, attr), vp, ve = choice
        rule.update({"role": role, "attr": attr, "admitted": vp, "excluded": ve})
    else:
        rule.update({"role": None})
    return rule


def bearer_decide(idx, attrs: Dict[str, Dict[str, str]], rule: Optional[dict]) -> Dict[Tuple[str, str], dict]:
    """Logbook 207 semantics, pair by pair (each pair once): {"conjecture", "cite" (intermediates of the paths cited),
    "reason"}."""
    out = {}
    if rule is None:
        return out
    for (x, z), ys in body_pairs_via(idx, rule["body"]).items():
        if rule["role"] is None:
            out[(x, z)] = {"conjecture": True, "cite": sorted(ys), "reason": "rule without context"}
            continue
        role, attr, ok, no = rule["role"], rule["attr"], rule["admitted"], rule["excluded"]
        if role in ("x", "z"):
            p = x if role == "x" else z
            v = attrs.get(p, {}).get(attr)
            if v == ok:
                out[(x, z)] = {"conjecture": True, "cite": sorted(ys), "reason": f"{p} is {ok}"}
            elif v is None:
                out[(x, z)] = {"conjecture": False, "cite": [], "reason": f"information missing: {attr} of {p}"}
            else:
                out[(x, z)] = {"conjecture": False, "cite": [], "reason": f"excluded: {p} is {v}"}
            continue
        adm = sorted(y for y in ys if attrs.get(y, {}).get(attr) == ok)
        unk = sorted(y for y in ys if attrs.get(y, {}).get(attr) is None)
        exc = sorted(y for y in ys if y not in adm and y not in unk)
        if adm:
            out[(x, z)] = {"conjecture": True, "cite": adm, "reason": "admissible path via " + ", ".join(f"{y} ({ok})" for y in adm)}
        elif unk:
            out[(x, z)] = {"conjecture": False, "cite": [], "reason": "information missing: " + ", ".join(f"{attr} of {y}" for y in unk)}
        else:
            out[(x, z)] = {"conjecture": False, "cite": [], "reason": "excluded: " + ", ".join(f"{y} is {attrs[y][attr]}" for y in exc)}
    return out


# ---------------------------------------------------------------- bearers the observations cannot separate (logbook 213, sandbox)
def bearer_candidates(rule: Optional[dict], min_support: int = 5, threshold: float = 0.3, min_excl: int = 20) -> List[dict]:
    """Every candidate of the learnt body's table with a proposed and an excluded value (n°207 bars, best separation
    per candidate), sorted by (role, attribute) so that the presentation order cannot matter. Several = undetermined."""
    out = []
    if rule is None:
        return out
    for (role, attr), cd in rule["table"].items():
        best = None
        for vp, dp in cd["values"].items():
            if vp is None or not (dp["pure_s"] >= min_support and dp["lower"] >= threshold):
                continue
            for ve, de in cd["values"].items():
                if ve is None or not (de["pure_s"] + de["pure_c"] >= min_excl and de["upper"] < threshold):
                    continue
                sep = dp["lower"] - de["upper"]
                if best is None or (sep, vp, ve) > best[0]:
                    best = ((sep, vp, ve), vp, ve, dp, de)
        if best:
            (sep, _a, _b), vp, ve, dp, de = best
            out.append({"role": role, "attr": attr, "admitted": vp, "excluded": ve, "separation": round(sep, 4),
                        "rate_admitted": dp["pure_s"] / (dp["pure_s"] + dp["pure_c"]),
                        "rate_excluded": de["pure_s"] / max(1, de["pure_s"] + de["pure_c"])})
    return sorted(out, key=lambda c: (c["role"], c["attr"], c["admitted"], c["excluded"]))


def _label(c: dict) -> str:
    return f"{'source' if c['role'] == 'x' else 'intermediate' if c['role'] == 'y' else 'target'} ({c['attr']}: {c['admitted']})"


def bearer_decide_all(idx, attrs: Dict[str, Dict[str, str]], rule: Optional[dict], cands: List[dict]) -> Dict[Tuple[str, str], dict]:
    """Logbook 213: each compatible bearer decides by n°207 semantics, shown separately ("per_bearer"); all conjecture
    -> conjecture ("bearer undetermined" when several), citing the intermediates admissible under every bearer; all
    abstain -> abstain; otherwise abstain "ambiguous bearer" with a discriminating observation (another pair of the same
    memory on which the bearers disagree, else the pair itself). Output independent of the order of cands."""
    out: Dict[Tuple[str, str], dict] = {}
    if rule is None or not cands:
        return out
    cands = sorted(cands, key=lambda c: (c["role"], c["attr"], c["admitted"], c["excluded"]))
    per = {}
    for c in cands:
        r = dict(rule, role=c["role"], attr=c["attr"], admitted=c["admitted"], excluded=c["excluded"])
        per[_label(c)] = bearer_decide(idx, attrs, r)
    labels = [_label(c) for c in cands]
    pairs = sorted(per[labels[0]])

    def state(d):                                     # logbook 223: 'cannot say' is not a 'no'
        return "yes" if d["conjecture"] else "cannot say" if d["reason"].startswith("information missing") else "no"
    states = {p: {state(per[l][p]) for l in labels} for p in pairs}
    diverging = [p for p in pairs if {"yes", "no"} <= states[p]]
    rates = {_label(c): (c["rate_admitted"], c["rate_excluded"]) for c in cands}
    for p in pairs:
        ds = {l: per[l][p] for l in labels}
        votes = {d["conjecture"] for d in ds.values()}
        status = "determined" if len(labels) == 1 else "undetermined"
        if votes == {True}:
            cite = sorted(set.intersection(*(set(d["cite"]) for d in ds.values())))
            out[p] = {"conjecture": True, "cite": cite, "bearer": status, "per_bearer": ds,
                      "reason": ds[labels[0]]["reason"] if len(labels) == 1 else "all compatible bearers admit it; bearer undetermined"}
        elif len(labels) > 1 and "yes" in states[p] and "no" not in states[p]:
            out[p] = {"conjecture": False, "cite": [], "bearer": "context unknown", "per_bearer": ds,
                      "reason": "context unknown: " + "; ".join(ds[l]["reason"][len("information missing: "):]
                                                                for l in labels if state(ds[l]) == "cannot say")}
        elif votes == {False} or "yes" not in states[p]:
            out[p] = {"conjecture": False, "cite": [], "bearer": status, "per_bearer": ds,
                      "reason": ds[labels[0]]["reason"] if len(labels) == 1 else "no compatible bearer admits it; bearer undetermined"}
        else:
            q = next((d for d in diverging if d != p), p)
            yes = sorted(l for l in labels if per[l][q]["conjecture"])
            no = sorted(l for l in labels if not per[l][q]["conjecture"])
            ra, re_ = rates[yes[0]]
            obs = {"pair": q, "question": f"{rule['target']}({q[0]},{q[1]})?", "yes_predicted_by": yes, "no_predicted_by": no,
                   "if_yes": f"favours {', '.join(yes)} x{ra / max(re_, 1e-9):.1f}",
                   "if_no": f"favours {', '.join(no)} x{(1 - re_) / max(1 - ra, 1e-9):.1f}"}
            out[p] = {"conjecture": False, "cite": [], "bearer": "ambiguous", "per_bearer": ds,
                      "reason": "ambiguous bearer: " + "; ".join(f"{l} says {'yes' if ds[l]['conjecture'] else 'no'}" for l in labels),
                      "observation": obs}
    return out


# ---------------------------------------------------------------- conjecture record (logbook 221, prototype)
def path_links(body, x: str, y: str, z: str) -> list:
    """The two told links (verb, a, b) of the path x -> y -> z for a body (r1, d1, r2, d2)."""
    r1, d1, r2, d2 = body
    return [(r1, x, y) if d1 == FWD else (r1, y, x), (r2, y, z) if d2 == FWD else (r2, z, y)]


def _unknown_wording(reason: str) -> str:
    return reason.replace("information missing", "context unknown")


def conjecture_record(idx, attrs: Dict[str, Dict[str, str]], rule: Optional[dict], cands: List[dict], pair: Tuple[str, str],
                      conflicts: Optional[list] = None) -> dict:
    """Assemble, for one pair, what n°208's bearer_learn and n°214's bearer_candidates / bearer_decide_all computed
    (no decision logic here). status: 'conjecture', 'abstain', 'no path' (the pair carries no learnt path) or 'no rule'."""
    x, z = pair
    conflicts = conflicts or []
    if rule is None:
        return {"claim": None, "status": "no rule", "conflicts": conflicts}
    target = rule["target"]
    out = {"claim": f"{target}({x},{z})", "rule": describe(rule["body"], target), "body": list(rule["body"]), "support": rule["support"],
           "counter": rule["counter"], "conflicts": conflicts}
    ys = body_pairs_via(idx, rule["body"]).get(pair)
    if not ys:
        out.update(status="no path", condition=[], bearers=[], paths=[])
        return out
    if cands:
        d = bearer_decide_all(idx, attrs, rule, cands)[pair]
        labels = sorted(d["per_bearer"])
        per = {l: {"prediction": "yes" if b["conjecture"] else "cannot say" if b["reason"].startswith("information missing")
                   else "no", "reason": _unknown_wording(b["reason"])}
               for l, b in d["per_bearer"].items()}
        bearer = d["bearer"]
    else:                                                        # a rule without context (n°208's bearer_decide)
        d = bearer_decide(idx, attrs, rule)[pair]
        labels, per, bearer = [], {}, "none"
    paths = []
    for y in sorted(ys):
        adm = []
        for c in cands:
            p = x if c["role"] == "x" else z if c["role"] == "z" else y
            if attrs.get(p, {}).get(c["attr"]) == c["admitted"]:
                adm.append(_label(c))
        paths.append({"via": y, "links": path_links(rule["body"], x, y, z), "admissible_under": sorted(adm),
                      "cited": y in d["cite"]})
    out.update(status="conjecture" if d["conjecture"] else "abstain", reason=_unknown_wording(d["reason"]),
               condition=[{"bearer": _label(c), "attr": c["attr"], "admitted": c["admitted"], "excluded": c["excluded"]} for c in
                          sorted(cands, key=lambda c: (c["role"], c["attr"]))],
               bearers=labels, bearer=bearer, per_bearer=per, paths=paths)
    if d.get("observation"):
        out["divergence"] = d["observation"]
    return out


def path_conjecture(lm, question: str, families: Dict[str, dict]) -> Optional[dict]:
    """Logbook 221-222 (prototype, grammar reader, opt-in by lm.path_conjectures, READ ONLY on the LivingMemory lm; kept in
    this experimental module so that no core module imports it): for a relation question the memory does not
    settle, the record of a two-link path conjecture: condition, compatible bearers, each bearer's prediction, the
    pair's paths with the bearers that admit them and the told sentence of each link. Learns with path_mining's
    bearer_learn / bearer_candidates / bearer_decide_all (rules and thresholds unchanged). families:
    {name: {"values": [...], "exclusive": bool}} (exclusive False by default). Writes nothing: no item, no source,
    no journal entry; never an answer of ask(). None when the option is off or the question is not a relation."""
    if not lm.path_conjectures:
        return None
    if lm.reader != "grammar":
        raise ValueError("path_conjecture: grammar reader only (prototype, logbook 221)")
    from grandnexus.memory.living import ATOM
    goals = lm.extractor.extract(question).goals
    m = ATOM.match(goals[0]) if goals else None
    if not m or m.group(1) or m.group(2) in ("is", "live"):
        return None
    target, a, b = m.group(2), m.group(3), m.group(4)
    links, link_src, told_kinds = [], {}, {}
    for i, it in enumerate(lm.lab.items):
        mm = ATOM.match(it[1]) if it[0] == "fact" else None
        if not mm or mm.group(1):
            continue
        rel, p, q = mm.group(2), mm.group(3), mm.group(4)
        if rel == "is":
            told_kinds.setdefault(p, set()).add(q)
        elif rel != "live":
            links.append((rel, p, q))
            link_src.setdefault((rel, p, q), []).append(lm.lab.src[i])
    attrs: Dict[str, Dict[str, str]] = {}
    conflicts = []
    for name, fam in sorted(families.items()):
        values = list(fam.get("values", []))
        for p, ks in sorted(told_kinds.items()):
            told = sorted(v for v in values if v in ks)
            if fam.get("exclusive", False):
                if len(told) == 1:
                    attrs.setdefault(p, {})[name] = told[0]
                elif len(told) > 1:
                    conflicts.append({"person": p, "family": name, "values": told})
            else:
                for v in told:
                    attrs.setdefault(p, {})[f"{name}:{v}"] = v
    idx = LinkIndex(links)
    gold = target_pairs(links, target)
    skip = frozenset() if (a, b) in gold else frozenset({(a, b)})     # logbook 223: the asked pair is not a counter-example
    rule = bearer_learn([(idx, gold)], [attrs], target, skip=skip) if links else None
    cands = bearer_candidates(rule) if rule else []
    involved = {a, b} | set(body_pairs_via(idx, rule["body"]).get((a, b), ())) if rule else {a, b}
    rec = conjecture_record(idx, attrs, rule, cands, (a, b), [c for c in conflicts if c["person"] in involved])
    for path in rec.get("paths", []):
        path["sources"] = [lm._support(link_src.get(tuple(l), [])) for l in path["links"]]
    rec["question"] = question
    return rec

