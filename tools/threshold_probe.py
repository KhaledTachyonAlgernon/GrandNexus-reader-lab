"""Offline numeric-guard audition (338). No models or production registration.

Compile one positive conditional in controlled English. The historical parser
only receives expressions regenerated from integers and fixed operators.
A measurement replaces its predecessor. The comparison is derived, never
a durable assertion. Only the guard evaluator varies between the three arms.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import logging
import operator
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from audit_proof import audit, make_packet  # noqa: E402
from grandnexus.cognition.perception import symbolic_parser as sp  # noqa: E402
from grandnexus.cognition.reasoning.symbolic_engine import (  # noqa: E402
    Formula, InferenceStrategy, Rule, SymbolicEngine, SymbolicEntityType,
)
from grandnexus.memory.working import WorkingMemory, WorkingMemoryConfig  # noqa: E402
from grandnexus.nexus_logic import ENGINE_VERSION, decide, parse  # noqa: E402

ARMS = ("raw", "legacy", "plain")
OPS = {"at least": (">=", operator.ge), "at most": ("<=", operator.le),
       "less than": ("<", operator.lt), "more than": (">", operator.gt),
       "exactly": ("==", operator.eq)}
MATH = {"+": operator.add, "-": operator.sub, "*": operator.mul}
NUM = r"(?:0|[1-9][0-9]{0,2})"
PATTERN = re.compile(
    r"if the ([a-z]+) is (" + "|".join(OPS) + r") (" + NUM + r")"
    r"(?: *([-+*]) *(" + NUM + r"))?, the ([a-z]+) is ([a-z]+)\.?", re.ASCII)


@dataclass(frozen=True)
class Guard:
    metric: str
    operator: str
    left: int
    operation: str | None
    right: int | None
    subject: str
    predicate: str

    def expression(self):
        rhs = str(self.left)
        if self.operation:
            rhs = f"({self.left} {self.operation} {self.right})"
        op = OPS[self.operator][0]
        return f"Eq(x, {rhs})" if op == "==" else f"x {op} {rhs}"

    def direct(self, value):
        limit = self.left
        if self.operation:
            limit = MATH[self.operation](limit, self.right)
        return OPS[self.operator][1](value, limit)


def read_rule(text):
    if not isinstance(text, str) or not text.isascii() or len(text) > 400:
        return None
    match = PATTERN.fullmatch(" ".join(text.lower().split()))
    if not match:
        return None
    metric, op, left, fn, right, subject, predicate = match.groups()
    if {metric, subject, predicate} & {"not", "no", "only", "unless", "if", "and", "or"}:
        return None
    if fn == "-" and int(left) < int(right):
        return None
    return Guard(metric, op, int(left), fn, int(right) if right else None, subject, predicate)


def evaluate(guard, value, arm):
    if arm == "plain":
        return guard.direct(value)
    parser = sp.SymbolicParser()
    parsed = parser.parse(guard.expression())
    if not parsed.success:
        return None
    if arm == "raw":
        result = parser.evaluate(parsed, {"x": value})
    else:
        # A SymPy Boolean after substitution has no numeric evalf(). Preserve
        # only exact truth atoms, leaving an unresolved symbolic result unknown.
        expr = parsed.sympy_expr
        if expr is None or not expr.is_Relational:
            return None
        x = sp.sympy.Symbol("x")
        if expr.free_symbols != {x} or expr.lhs != x or expr.rel_op != OPS[guard.operator][0]:
            return None
        result = expr.subs(x, value)
    if result is True or result is sp.sympy.true:
        return True
    if result is False or result is sp.sympy.false:
        return False
    return None


def atom(name, identity):
    return Formula(entity_id=identity, entity_type=SymbolicEntityType.ATOM, symbol=name)


def check_nx(trigger, outcome, condition, answer):
    """Check the active formal proof, not translation fidelity."""
    premise = (trigger + ". ") if condition is True else ""
    program = f"{premise}{trigger} => {outcome}. ? {outcome}."
    parsed = parse(program)
    if parsed.rejections or decide(parsed, use_knowledge=False).answer != answer:
        raise ValueError("NX disagrees with forward chaining")
    result = audit(dict(program=program, claim=answer, used=["s1", "s2"] if answer == "yes" else []))
    if result["status"] != "verified":
        raise ValueError("unverified support")
    return make_packet(program, result)


def abstain():
    return dict(condition=None, answer="unknown", sources=[])


class Session:
    """One named rule and one current reading. Retain the source events for replay."""

    def __init__(self, text, arm):
        if arm not in ARMS:
            raise ValueError("unknown arm")
        self.arm = arm
        self.memory = WorkingMemory(WorkingMemoryConfig(capacity=2))
        self.memory.store_item(text, "rule", item_id="rule")
        self.events = []
        self.guard = read_rule(text)
        if self.guard is None:
            return
        self.engine = SymbolicEngine()
        self.trigger = atom("guard_" + self.guard.metric, "guard")
        self.goal = atom("state_" + self.guard.subject + "_" + self.guard.predicate, "goal")
        rule = Rule(entity_id="implication", premises=[self.trigger], conclusion=self.goal)
        if not self.engine.add_rule(rule, source="rule"):
            raise ValueError("rule not stored")

    def observe(self, source, value, explain=False):
        if type(value) is not int or not 0 <= value <= 999:
            raise ValueError("measurement out of range")
        if not isinstance(source, str) or not source or source == "rule" or any(s == source for s, _ in self.events):
            raise ValueError("each observation needs a distinct source")
        if self.events:
            if not self.memory.update_item("current", new_content=(source, value)):
                raise ValueError("missing observation")
        else:
            self.memory.store_item((source, value), "instrument", item_id="current")
        self.events.append((source, value))
        active = self.memory.get_item("current").content
        text = self.memory.get_item("rule").content
        if active != self.events[-1] or read_rule(text) != self.guard:
            raise ValueError("stale memory")
        if self.guard is None:
            return abstain()

        kb = self.engine.knowledge_base
        if kb.get_fact("guard") is not None and not kb.remove_fact("guard"):
            raise ValueError("retraction failed")
        condition = evaluate(self.guard, active[1], self.arm)
        if condition is True and not self.engine.add_fact(self.trigger, source=active[0]):
            raise ValueError("measurement not registered")
        proof = self.engine.prove(self.goal, InferenceStrategy.FORWARD_CHAINING)
        if proof.message or proof.success != (condition is True):
            raise ValueError("unexpected proof state")
        answer = "yes" if proof.success else "unknown"
        sources = []
        if proof.success:
            step, = proof.inference_steps
            if (step.rule_id, step.premises, step.conclusion) != ("implication", ["guard"], "goal"):
                raise ValueError("unexpected support")
            sources = [kb.provenance[k] for k in (step.rule_id, *step.premises)]
            if sources != ["rule", active[0]]:
                raise ValueError("stale citation")
        packet = check_nx(self.trigger.symbol, self.goal.symbol, condition, answer)
        result = dict(condition=condition, answer=answer, sources=sources)
        if explain:
            result.update(rule=text, measurement=dict(source=active[0], metric=self.guard.metric,
                          value=active[1]), comparison=self.guard.expression(), packet=packet)
        return result


def replay(text, events, arm="legacy"):
    """Build from raw source events alone. Never reload an old condition."""
    session = Session(text, arm)
    return [session.observe(source, value, explain=True) for source, value in events]


def verify(text, events, evidence):
    """Check current support against the supplied source journal and integer math."""
    if not events or not isinstance(evidence, dict) or read_rule(text) is None:
        return False
    expected = replay(text, events, "plain")[-1]
    return (json.dumps(evidence, sort_keys=True) == json.dumps(expected, sort_keys=True)
            and audit(evidence["packet"])["status"] == "verified")


def probe(request, explain=False):
    if not isinstance(request, dict) or set(request) != {"rule", "before", "after"}:
        raise ValueError("rule, before and after required")
    result = {}
    for arm in ARMS:
        session = Session(request["rule"], arm)
        result[arm] = [session.observe(label, request[label], explain=explain)
                       for label in ("before", "after")]
    return result


def demo():
    text = "If the load is at least 3 + 5, the gate is open."
    events = [("meter_1", 8), ("meter_2", 7), ("meter_3", 9)]
    history = replay(text, events)
    print(text)
    for n, result in enumerate(history, start=1):
        if not verify(text, events[:n], result):
            raise ValueError("source replay failed")
        print(json.dumps(result, sort_keys=True))
    if verify(text, events, history[0]):
        raise ValueError("obsolete proof accepted")
    print("VERIFIED: current evidence only. A false guard does not prove a negative.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--jsonl", action="store_true")
    parser.add_argument("--explain", action="store_true", help="include the active source and NX packet")
    args = parser.parse_args()
    if args.explain and not args.jsonl:
        parser.error("--explain requires --jsonl")
    if not sp.HAS_SYMPY:
        parser.error("this comparison needs SymPy")
    # The raw arm logs expected evaluation failures. Keep stderr for failures
    # of the experiment itself. Never serialize an input as part of an error.
    logging.getLogger("GrandNexus.Perception.SymbolicParser").setLevel(logging.CRITICAL)
    if args.dry_run:
        paths = [Path(__file__), ROOT / "tools/audit_proof.py", Path(sp.__file__),
                 ROOT / "grandnexus/cognition/reasoning/symbolic_engine.py",
                 ROOT / "grandnexus/memory/working.py", ROOT / "grandnexus/nexus_logic/core.py"]
        hashes = {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                  for p in paths}
        print(json.dumps(dict(sha256_lf=hashes, sympy=sp.sympy.__version__,
                              python=sys.version.split()[0], nx=ENGINE_VERSION), sort_keys=True))
    elif args.jsonl:
        sys.stdin.reconfigure(encoding="utf-8-sig")
        sys.stdout.reconfigure(encoding="utf-8")
        for number, line in enumerate(sys.stdin, start=1):
            try:
                result = probe(json.loads(line), explain=args.explain)
            except (TypeError, ValueError, RecursionError):
                parser.error(f"invalid input or proof at line {number}")
            print(json.dumps(result), flush=True)
    else:
        demo()


if __name__ == "__main__":
    main()
