"""Independent certificate checks for small, ground, strict NX programs.

One JSON request per line: {"program": "...", "claim": "yes", "used": ["s1"]}.
Omit claim and used to audit the reference engine. Optional "omit" contains
stable premise IDs to deactivate before computing either verdict. All checks use the original
source IDs, never a case assumption. A repair is an alternative certificate,
not a mutation of the given reading or its verdict.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grandnexus.nexus_logic import Lit, decide, parse  # noqa: E402
from grandnexus.nexus_logic.core import _split_line  # noqa: E402

VERDICTS = {"yes", "no", "unknown", "contradictory"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def solve(clauses, values=frozenset()):
    """Bounded DPLL. Unit propagation, then split on a shortest open clause."""
    while clauses:
        if any(not c for c in clauses):
            return None
        shortest = min(clauses, key=len)
        x = min(shortest, key=lambda a: (abs(a), a))
        if len(shortest) > 1:
            found = solve([frozenset([x]), *clauses], values)
            if found is not None:
                return found
            x = -x
        values = values | {x}
        clauses = [c - {-x} for c in clauses if x not in c]
    return values


def name(atom):
    if atom.pred == "prop" and len(atom.args) == 1:
        return str(atom.args[0])
    return str(atom)


def display(expr):
    if isinstance(expr, Lit):
        return ("not " if expr.neg else "") + name(expr.atom)
    if expr[0] == "not":
        return "not " + display(expr[1])
    op = " & " if expr[0] == "and" else " | "
    return "(" + display(expr[1]) + op + display(expr[2]) + ")"


class Theory:
    def __init__(self, p):
        require(not p.rejections and not p.sames and not p.lets, "syntax_or_alias")
        require(len(p.questions) == 1 and p.questions[0], "one_question")
        question = p.questions[0]
        if question[0] == "formula":
            self.expression = question[1]
        else:
            require(len(question) == 1 and isinstance(question[0], Lit), "ground_question")
            self.expression = question[0]
        require(p.n_statements <= 100, "statement_limit")
        self.ids, self.clauses = {}, {}

        def signed(lit):
            require(not lit.vars() and all(isinstance(a, str) and
                    not a.startswith("typical_") for a in lit.atom.args), "ground_symbols_only")
            i = self.ids.setdefault(lit.atom, len(self.ids) + 1)
            require(i <= 12, "atom_limit")
            return -i if lit.neg else i

        def add(sid, knowledge, body, heads):
            require(not knowledge, "strict_only")
            self.clauses[sid] = frozenset([-signed(x) for x in body] +
                                          [signed(x) for x in heads])

        # Definitional clauses describe the query, never additional evidence.
        # User atoms are 1..12. Gate variables are excluded from returned models.
        self.gates = []
        next_gate = 13

        def encode(node):
            nonlocal next_gate
            if isinstance(node, Lit):
                return signed(node)
            if node[0] == "not":
                return -encode(node[1])
            require(node[0] in ("and", "or"), "query_operator")
            a, b = encode(node[1]), encode(node[2])
            g = next_gate
            require(g < 77, "formula_limit")
            next_gate += 1
            if node[0] == "and":
                definitions = [{-g, a}, {-g, b}, {g, -a, -b}]
            else:
                definitions = [{g, -a}, {g, -b}, {-g, a, b}]
            self.gates.extend(map(frozenset, definitions))
            return g

        self.goal = encode(self.expression)
        self.variables = range(1, next_gate)
        for lit, sid, k in p.facts:
            add(sid, k, (), [lit])
        for lits, sid, k in p.disjunctions:
            add(sid, k, (), lits)
        for rule in p.rules:
            add(rule.sid, rule.knowledge, rule.body, [rule.head])
        for rule in p.drules:
            add(rule.sid, rule.knowledge, rule.body, rule.heads)
        self.sources = sorted(self.clauses, key=lambda s: int(s[1:]))
        self.names = {i: name(a) for a, i in self.ids.items()}
        require(len(set(self.names.values())) == len(self.ids), "ambiguous_atom")

    def model(self, refs, hypothesis=None):
        clauses = [self.clauses[k] for k in refs]
        if hypothesis is not None:
            clauses.extend(self.gates)
            clauses.append(frozenset([hypothesis]))
        found = solve(clauses)
        if found is None:
            return None
        # Complete don't-care atoms, then check every clause on the total model.
        assignment = {i if i in found else -i for i in self.variables}
        require(all(c & assignment for c in clauses), "invalid_model")
        return {key: i in assignment for i, key in self.names.items()}

    def counter(self, refs, claim):
        return self.model(refs, {"yes": -self.goal, "no": self.goal,
                                 "contradictory": None}[claim])

    def minimize(self, refs, claim):
        # The full verdict is already established. Every subset of a consistent
        # theory stays consistent. For a conflict preserve unsatisfiability.
        keep = list(refs)
        for sid in reversed(refs):
            smaller = [s for s in keep if s != sid]
            if self.counter(smaller, claim) is None:
                keep = smaller
        return keep

    def broken(self, model):
        vals = {i if model[n] else -i for i, n in self.names.items()}
        return [s for s in self.sources if not vals & self.clauses[s]]


def statements(text):
    """Match NX source numbers, including queries and multiple statements per line."""
    result = {}
    for number, line in enumerate(text.splitlines(), 1):
        raw = line.strip()
        if raw.startswith(("```", "#")):
            # parse() would silently skip this entire line, even with a premise.
            raise ValueError(f"unread_line {number}")
        for segment in _split_line(raw):
            result[f"s{len(result) + 1}"] = (number, segment)
    return result


def program_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check(request):
    text = request["program"]
    require(isinstance(text, str) and len(text) <= 16000, "program_size")
    require(not re.search(r"\blet\s+\w+\s*=", text), "arithmetic")
    digest = program_hash(text)
    for field in ("expect_sha", "program_sha256"):
        require(request.get(field, digest) == digest, "program_changed")
    entries = statements(text)
    p = parse(text)
    t = Theory(p)
    require(not p.notes and len(entries) == len(t.sources) + 1 and
            set(t.sources) <= entries.keys(), "unaccounted_input")
    # Filter *after* parse. Removing the first fact must not rename the next.
    omit = request.get("omit", [])
    require(isinstance(omit, list) and all(s in t.sources for s in omit), "unknown_withdrawal")
    if omit:
        p.facts = [x for x in p.facts if x[1] not in omit]
        p.disjunctions = [x for x in p.disjunctions if x[1] not in omit]
        p.rules = [x for x in p.rules if x.sid not in omit]
        p.drules = [x for x in p.drules if x.sid not in omit]
        t.sources = [s for s in t.sources if s not in omit]
    pos, neg = t.model(t.sources, t.goal), t.model(t.sources, -t.goal)
    full = ("unknown" if neg is not None else "yes") if pos is not None else (
        "no" if neg is not None else "contradictory")
    automatic = "used" not in request or "claim" not in request
    if automatic:
        v = decide(p, use_knowledge=False)
        claim = request.get("claim", v.answer)
        used = request.get("used", [s for s in v.used if s != "hypothesis"])
    else:
        claim, used = request["claim"], request["used"]
    require(claim in VERDICTS and isinstance(used, list) and all(
        isinstance(s, str) for s in used), "claim_or_ids")
    missing = sorted(set(used) - set(t.sources))
    known = [s for s in t.sources if s in used]
    status, support, counter = "verified", None, None
    if claim != full:
        status = "wrong"
        # A wrong definite claim needs a counterexample from the full theory.
        # An inconsistent theory has none: return its inconsistent core.
        if claim != "unknown":
            counter = t.counter(t.sources, claim)
    elif claim != "unknown":
        counter = t.counter(known, claim)
        if missing or counter is not None:
            status = "insufficient"
    elif missing:
        status = "insufficient"

    if full != "unknown":
        support = t.minimize(known if status == "verified" else t.sources, full)
    models = [pos, neg] if full == "unknown" else []
    return dict(status=status, claim=claim, full=full, used=used, missing=missing,
                program_sha256=digest, evidence={s: entries[s][1] for s in support or []},
                support=support, countermodel=counter, models=models,
                broken=t.broken(counter) if counter is not None else [],
                sources=t.sources, omitted=omit, query=display(t.expression),
                added=[s for s in support or [] if s not in known])


def make_packet(program, result):
    """Export the original proposal and its independently replayable correction."""
    require(result["full"] and result["program_sha256"] == program_hash(program), "program_changed")
    packet = dict(format="nx-proof-1", program=program, program_sha256=result["program_sha256"],
                  original=dict(claim=result["claim"], used=result["used"]),
                  omit=result["omitted"], claim=result["full"], used=result["support"] or [],
                  evidence=result["evidence"], models=result["models"])
    # Detect accidental edits. This is not a signature or proof of authorship.
    packet["packet_sha256"] = program_hash(json.dumps(packet, sort_keys=True))
    return packet


def audit(request):
    try:
        result = check(request)
        if "format" in request or "original" in request or "packet_sha256" in request:
            original = request["original"]
            before = check(dict(program=request["program"], omit=request["omit"],
                                used=original["used"], claim=original["claim"]))
            expected = make_packet(request["program"], before)
            require(result["status"] == "verified" and
                    json.dumps(expected, sort_keys=True) == json.dumps(request, sort_keys=True),
                    "packet_changed")
        return result
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError, OverflowError) as exc:
        return dict(status="unsupported", full=None, support=None, countermodel=None,
                    reason=str(exc) if isinstance(exc, ValueError) else "invalid_input")


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8-sig")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except ValueError:
            request = {}
        print(json.dumps(audit(request)), flush=True)
