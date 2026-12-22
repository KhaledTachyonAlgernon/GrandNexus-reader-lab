"""Opt-in conclusion register for closed category questions (logbook 340).

Only the journal and the occurrence IDs are durable evidence. Recompute the
whole watched set with the existing NX bridge. No answer is ever a premise.
Single writer, bounded offline histories. No index or production hooks.
"""
from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from grandnexus.cognition.living import LivingMemory  # noqa: E402
from grandnexus.memory.living import (  # noqa: E402
    ATOM, unknown_reason, verdict_note, verdict_support,
)
from grandnexus.nexus_logic import ENGINE_VERSION  # noqa: E402
from what_if import isolated_copy  # noqa: E402

FORMAT = "gn-conclusions-1"
FIELDS = {"tell": {"op", "id", "text"}, "retract": {"op", "id"},
          "correct": {"op", "id", "new_id", "text"}, "reload": {"op"}}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def goal(memory, question):
    require(isinstance(question, str) and len(question) <= 200 and
            re.fullmatch(r"Is [a-z]+ (?:an? )?[a-z]+\?", question.strip(), re.I | re.ASCII),
            "expected one closed category question")
    goals = memory.extractor.extract(question).goals
    require(len(goals) == 1 and goals[0].startswith("is(") and ATOM.fullmatch(goals[0]),
            "unreadable goal")
    return goals[0]


def check_category(item):
    if item[0] == "fact":
        literal = item[1]
    else:
        require(item[0] == "univ", "unsupported premise")
        literal = item[3].proposition("sample")
    match = ATOM.fullmatch(literal)
    require(match and match.group(2) == "is", "expected a category premise")


def checked_sources(memory, positions):
    """Match item -> source index -> journal position -> external ID, not text."""
    require(not memory.incomplete, "incomplete replay")
    journal = memory.journal
    tells = {n for n, entry in enumerate(journal) if entry[0] == "tell"}
    require(tells == set(positions.values()) and len(tells) == len(positions), "invalid positions")
    retired = memory.retracted()
    require(set(retired) <= tells, "withdrawal must target a telling")
    active = {pos: key for key, pos in positions.items() if pos not in retired}
    owners = []
    require(len(memory.lab.items) == len(memory.lab.src), "source count")
    for item, (sid, quote) in zip(memory.lab.items, memory.lab.src):
        check_category(item)
        require(type(sid) is int and 0 <= sid < len(memory.sources), "invalid source")
        record = memory.sources[sid]
        pos = record["journal"]
        require(pos in active and quote is None and journal[pos] == ["tell", record["text"]],
                "retired or unmatched source")
        owners.append(active[pos])
    require(owners == list(active.values()), "each active occurrence must own one premise")
    return owners


def conclude(items, owners, target):
    answer, note = verdict_note(items, target)
    require(not unknown_reason(answer, note), "resource limit")
    explained, used = verdict_support(items, target)
    require(explained == answer, "verdict and proof disagree")
    if answer == "unknown":
        return {"answer": answer, "sources": []}
    require(answer in ("yes", "no", "contradictory") and used, "missing proof")
    require(all(0 <= k < len(items) for k in used), "unknown premise")
    # Validate that the cited set suffices on its own, in addition to the
    # verdict obtained with ALL active premises (including remote conflicts).
    reduced, _ = verdict_note([items[k] for k in used], target)
    require(reduced == answer, "insufficient citation")
    return {"answer": answer, "sources": [owners[k] for k in used]}


@dataclass(frozen=True)
class Snapshot:
    memory: LivingMemory
    positions: dict
    answers: list
    events: tuple


def advance(old, event, by_text):
    """Build an isolated proposal. Neither a failed edit nor a query mutates old."""
    require(isinstance(event, dict) and isinstance(event.get("op"), str) and
            set(event) == FIELDS.get(event["op"]), "invalid event")
    op = event["op"]
    require(op != "reload", "reload is not a stored assertion")
    key = event["id"]
    require(isinstance(key, str) and key.strip() and len(key) <= 128, "invalid ID")
    memory = isolated_copy(old.memory)
    positions = dict(old.positions)
    if op in ("retract", "correct"):
        require(key in positions, "unknown ID")
        pos = positions[key]
        require(0 <= pos < len(memory.journal) and memory.journal[pos][0] == "tell",
                "withdrawal must target a telling")
        text = memory.journal[pos][1]
        if by_text:
            memory.retract(text)
        else:
            retired = set(memory.retracted())
            require(pos not in retired, "ID already withdrawn")
            memory._replay(memory.journal + [["retract", text, [pos]]])
            require(set(memory.retracted()) == retired | {pos}, "withdrawal not applied exactly")
    if op in ("tell", "correct"):
        new = event.get("new_id", key)
        require(isinstance(new, str) and new.strip() and len(new) <= 128 and new not in positions,
                "ID must be new")
        text = event["text"]
        require(isinstance(text, str) and len(text) <= 300 and
                re.fullmatch(r"(?:(?:all|every|each|any) [a-z]+ (?:are|is) (?:not )?"
                             r"|no [a-z]+ (?:are|is) |[a-z]+ is (?:not )?)"
                             r"(?:an? )?[a-z]+\.?", text.strip(), re.I | re.ASCII),
                "one English assertion per occurrence")
        require(memory.tell(text) == 1, "expected exactly one premise")
        positions[new] = len(memory.journal) - 1
    return memory, positions


def delta(previous, current):
    if previous["answer"] != current["answer"]:
        return "verdict"
    return "support" if set(previous["sources"]) != set(current["sources"]) else "stable"


class Registry:
    """One transactional projection. IDs are immutable and scoped to one history."""

    def __init__(self, questions, *, by_text=False):
        require(isinstance(questions, (list, tuple)) and questions, "no questions")
        self.questions = tuple(questions)
        memory = LivingMemory(reader="grammar")
        self._targets = tuple(goal(memory, q) for q in self.questions)
        self._by_text = by_text
        self._state = Snapshot(memory, {}, [conclude([], [], g) for g in self._targets], ())

    def _stage(self, event):
        memory, positions = advance(self._state, event, self._by_text)
        owners = checked_sources(memory, positions)
        answers = [conclude(memory.lab.items, owners, target) for target in self._targets]
        return Snapshot(memory, positions, answers, self._state.events + (event,))

    def apply(self, event, *, explain=False):
        event = copy.deepcopy(event)
        old = self._state
        if event == {"op": "reload"}:
            proposed = self.loads(self.dumps())._state
            require(proposed.answers == old.answers, "replay disagreement")
        else:
            proposed = self._stage(event)
        rows = []
        for question, before, now in zip(self.questions, old.answers, proposed.answers):
            row = dict(copy.deepcopy(now), change=delta(before, now))
            if explain:
                row.update(question=question, event=copy.deepcopy(event), previous=copy.deepcopy(before),
                           lost=[s for s in before["sources"] if s not in now["sources"]],
                           gained=[s for s in now["sources"] if s not in before["sources"]],
                           citations=[{"id": s, "position": proposed.positions[s],
                                       "text": proposed.memory.journal[proposed.positions[s]][1]}
                                      for s in now["sources"]])
            rows.append(row)
        self._state = proposed
        return rows

    def _data(self):
        return dict(format=FORMAT, questions=self.questions, by_text=self._by_text,
                    events=self._state.events)

    def report(self):
        return dict(revision=digest(self._data()), answers=copy.deepcopy(self._state.answers))

    def verify(self, report):
        """Check evidence against this history, including after an ABA change."""
        return (isinstance(report, dict) and canonical(report) == canonical(self.report())
                and canonical(report) == canonical(self.loads(self.dumps()).report()))

    def dumps(self):
        data = self._data()
        return canonical(dict(data=data, sha256=digest(data)))

    @classmethod
    def loads(cls, payload):
        obj = json.loads(payload)
        require(isinstance(obj, dict) and set(obj) == {"data", "sha256"}, "bad envelope")
        data = obj["data"]
        require(isinstance(data, dict) and set(data) == {"format", "questions", "by_text", "events"}
                and obj["sha256"] == digest(data) and data["format"] == FORMAT
                and type(data["by_text"]) is bool and isinstance(data["events"], list),
                "invalid or damaged history")
        register = cls(data["questions"], by_text=data["by_text"])
        for event in data["events"]:
            register._state = register._stage(event)
        return register


def compare(case, explain=False):
    require(isinstance(case, dict) and set(case) == {"questions", "events"} and
            isinstance(case["events"], list), "expected questions and events")
    result = {}
    for arm in ("states", "baseline"):
        register = Registry(case["questions"], by_text=arm == "baseline")
        result[arm] = [register.apply(event, explain=explain) for event in case["events"]]
    return result


def demo():
    register = Registry(["Is Ada patient?"])
    events = [
        {"op": "tell", "id": "rule", "text": "Every pilot is patient."},
        {"op": "tell", "id": "log", "text": "Ada is a pilot."},
        {"op": "tell", "id": "witness", "text": "Ada is a pilot."},
        {"op": "retract", "id": "log"},
        {"op": "reload"},
        {"op": "retract", "id": "witness"},
    ]
    print(register.questions[0])
    for event in events:
        row, = register.apply(event)
        print(f'{event["op"]:8} {event.get("id", ""):8} {row["answer"]:8} '
              f'{row["change"]:8} {", ".join(row["sources"]) or "-"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--jsonl", action="store_true")
    parser.add_argument("--explain", action="store_true", help="include old support, changes and quoted sources")
    args = parser.parse_args()
    if args.explain and not args.jsonl:
        parser.error("--explain requires --jsonl")
    if args.dry_run:
        paths = ["tools/conclusion_registry.py", "tools/what_if.py",
                 "grandnexus/cognition/living.py", "grandnexus/memory/living.py",
                 "grandnexus/cognition/perception/premise_extractor.py",
                 "grandnexus/nexus_logic/core.py", "grandnexus/nexus_logic/bridge.py"]
        hashes = {p: hashlib.sha256((ROOT / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                  for p in paths}
        print(canonical(dict(sha256_lf=hashes, python=sys.version.split()[0], nx=ENGINE_VERSION)))
    elif args.jsonl:
        sys.stdin.reconfigure(encoding="utf-8-sig")
        sys.stdout.reconfigure(encoding="utf-8")
        for number, line in enumerate(sys.stdin, start=1):
            try:
                result = compare(json.loads(line), args.explain)
            except (TypeError, ValueError, RecursionError):
                parser.error(f"invalid scenario or unverifiable proof on line {number}")
            print(canonical(result), flush=True)
    else:
        demo()


if __name__ == "__main__":
    main()
