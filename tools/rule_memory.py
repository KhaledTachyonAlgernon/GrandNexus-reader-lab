"""Read, retain and revise a small English rule set for one named subject (342).

Examples: python -B tools/rule_memory.py
          python -B tools/rule_memory.py --jsonl --explain < examples.jsonl
The journal is authoritative. Only sentence readings are reusable. All proofs
are rebuilt on the active clauses. Production readers and NX are unchanged.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from audit_proof import audit, make_packet, require  # noqa: E402
from audit_translation import Reader, word  # noqa: E402
from conclusion_registry import FIELDS, canonical, delta, digest  # noqa: E402
from grandnexus.nexus_logic import ENGINE_VERSION  # noqa: E402

FORMAT = "gn-rule-history-1"
ARMS = ("memory", "reread", "append")


def query(question):
    require(isinstance(question, str) and question.isascii(), "question")
    m = re.fullmatch(r"is ([a-z]+) (?:an? )?([a-z]+)\?", question.strip().lower())
    require(m, "expected a positive category question about a named subject")
    return word(m[1]), word(m[2])


@dataclass(frozen=True)
class Reading:
    text: str
    nx: str | None
    reason: str | None = None


def read(text, person):
    """Read one occurrence with no context from earlier, possibly retired text."""
    try:
        phrase = " ".join(text.lower().split())
        require(text.isascii() and re.fullmatch(r"[a-z ,]+\.", phrase), "one_sentence")
        require(not re.search(r"\b(?:non|unless|only|or|except|formerly|potentially|"
                              r"reportedly|allegedly|unlikely|presumed|suspected)\b", phrase), "scope")
        # A generic or plural subject of "if" must not become the individual.
        named = person + " is "
        if phrase.startswith("if "):
            require(phrase.startswith("if " + named), "conditional_subject")
            require(re.search(rf"(?:, (?:then )?| then )(?:{person} is|she is|he is|it is|they are) ",
                              phrase), "consequent_subject")
        elif " if " in phrase:
            require(phrase.startswith(named) and re.search(
                rf" if (?:{person} is|she is|he is|it is|they are) ", phrase), "conditional_subject")
        else:
            require(phrase.startswith((named, "every ", "no ", "anyone who ", "everyone who ")),
                    "subject_or_quantifier")
        reader = Reader()
        reader.person = person
        clauses = reader.read(text)
        require(len(clauses) == 1, "one_head")
        clause = clauses[0]
        require(len(clause.body) <= 2, "too_many_conditions")
        require(not set(clause.body) & {"not " + v for v in clause.body}, "impossible_body")
        return Reading(text, clause.nx())
    except ValueError as exc:
        # Keep rejected text as evidence. Silently dropping it could preserve
        # an old affirmative answer after a change of meaning.
        return Reading(text, None, str(exc))


def occurrence(key):
    require(isinstance(key, str) and key.strip() and len(key) <= 128, "invalid occurrence")
    return key


def project(events, append):
    """Resolve immutable IDs before compilation. A correction is one event."""
    live, all_text = {}, {}
    for e in events:
        require(isinstance(e, dict) and isinstance(e.get("op"), str) and
                e["op"] != "reload" and set(e) == FIELDS.get(e["op"]), "invalid edit")
        op, key = e["op"], occurrence(e["id"])
        if op != "tell":
            require(key in live, "inactive target")
            del live[key]
        if op != "retract":
            new, text = occurrence(e.get("new_id", key)), e["text"]
            require(new not in all_text, "reused occurrence")
            require(isinstance(text, str) and text.strip() and len(text) <= 500, "source size")
            live[new] = all_text[new] = text
    return all_text if append else live


def infer(readings, goal):
    blocked = [key for key, r in readings.items() if r.nx is None]
    if blocked:
        return dict(answer="review", sources=[], blocked=blocked), None
    program = "\n".join([r.nx for r in readings.values()] + [f"? {goal}."])
    check = audit(dict(program=program))
    require(check["status"] == "verified", "NX result or support failed the proof check")
    owners = {f"s{i}": key for i, key in enumerate(readings, 1)}
    require(set(check["sources"]) == set(owners), "unmapped clause")
    packet = make_packet(program, check)
    require(audit(packet)["status"] == "verified", "certificate failed replay")
    sources = [owners[s] for s in owners if s in packet["used"]]
    require(bool(sources) == (check["full"] != "unknown"), "missing proof")
    return dict(answer=check["full"], sources=sources, blocked=[]), packet


def change(previous, result):
    kind = delta(previous, result)
    if kind == "stable" and set(previous["blocked"]) != set(result["blocked"]):
        return "support"
    return kind


@dataclass(frozen=True)
class State:
    journal: tuple
    readings: dict
    result: dict
    packet: dict | None
    reads: int


class RuleMemory:
    """Single writer. Journal strings are canonical copies of accepted edits."""

    def __init__(self, question, arm="memory"):
        require(arm in ARMS, "unknown arm")
        self._person, self._goal = query(question)
        self._question, self._arm = question, arm
        answer, packet = infer({}, self._goal)
        self._state = State((), {}, answer, packet, 0)

    @property
    def reads(self):
        return self._state.reads

    def _build(self, journal, cache, reads):
        texts = project(map(json.loads, journal), self._arm == "append")
        require(len(texts) <= 80, "too many active sentences")
        active = {}
        for key, text in texts.items():
            if key in cache:
                require(cache[key].text == text, "source changed under the same ID")
                active[key] = cache[key]
            else:
                active[key] = read(text, self._person)
                reads += 1
        result, packet = infer(active, self._goal)
        return State(journal, active, result, packet, reads)

    def apply(self, event, *, explain=False):
        old = self._state
        if event == {"op": "reload"}:
            replay = self.loads(self.dumps())._state
            require((old.result, old.readings, old.packet) == (replay.result, replay.readings, replay.packet),
                    "reload mismatch")
            new = State(replay.journal, replay.readings, replay.result, replay.packet, old.reads + replay.reads)
        else:
            cache = {} if self._arm == "reread" else old.readings
            new = self._build(old.journal + (canonical(event),), cache, old.reads)
        row = dict(new.result, change=change(old.result, new.result))
        if explain:
            row.update(event=event, previous=old.result, evidence=self._evidence(new))
        # Return detached values and publish only after verifying the whole step.
        out = json.loads(canonical(row))
        self._state = new
        return out

    def _history(self, state):
        return dict(format=FORMAT, question=self._question, arm=self._arm,
                    events=[json.loads(line) for line in state.journal])

    def _evidence(self, state):
        return dict(revision=digest(self._history(state)), question=self._question,
                    result=state.result, proof=state.packet,
                    active=[dict(id=k, text=r.text, nx=r.nx, reason=r.reason)
                            for k, r in state.readings.items()])

    def report(self):
        return json.loads(canonical(self._evidence(self._state)))

    def verify(self, report):
        """Check the current revision, source alignment and proof by fresh reading."""
        return (report == self.report() and report == self.loads(self.dumps()).report())

    def dumps(self):
        history = self._history(self._state)
        return canonical(dict(history=history, sha256=digest(history)))

    @classmethod
    def loads(cls, payload):
        obj = json.loads(payload)
        require(isinstance(obj, dict) and set(obj) == {"history", "sha256"}, "envelope")
        h = obj["history"]
        require(isinstance(h, dict) and set(h) == {"format", "question", "arm", "events"}
                and h["format"] == FORMAT and isinstance(h["events"], list)
                and obj["sha256"] == digest(h), "damaged history")
        restored = cls(h["question"], h["arm"])
        restored._state = restored._build(tuple(map(canonical, h["events"])), {}, 0)
        return restored


def compare(case, explain=False):
    require(isinstance(case, dict) and set(case) == {"question", "events"}
            and isinstance(case["events"], list), "case format")
    result = {"reads": {}}
    for arm in ARMS:
        book = RuleMemory(case["question"], arm)
        result[arm] = [book.apply(e, explain=explain) for e in case["events"]]
        result["reads"][arm] = book.reads
    return result


def demo():
    question = "Is Mira eligible?"
    events = [
        dict(op="tell", id="a", text="Mira is calm."),
        dict(op="tell", id="b", text="If Mira is calm, she is eligible."),
        dict(op="correct", id="b", new_id="c", text="Every calm pilot is eligible."),
        dict(op="tell", id="d", text="Mira is a pilot."),
        dict(op="reload"),
        dict(op="tell", id="e", text="Mira is not eligible."),
        dict(op="retract", id="e"),
        dict(op="correct", id="c", new_id="f", text="Mira is eligible only if she is calm."),
        dict(op="correct", id="f", new_id="g", text="No calm pilot is eligible."),
    ]
    print(question)
    book = RuleMemory(question)
    for event in events:
        row = book.apply(event)
        action = " ".join(event.get(k, "") for k in ("op", "id", "new_id", "text")).strip()
        print(action)
        print(f"  {row['answer']} ({row['change']})   sources={row['sources']}   review={row['blocked']}")


def fingerprints():
    paths = ["tools/rule_memory.py", "tools/conclusion_registry.py", "tools/what_if.py",
             "tools/audit_translation.py", "tools/audit_proof.py", "grandnexus/nexus_logic/core.py",
             "grandnexus/cognition/living.py", "grandnexus/memory/living.py"]
    return dict(python=sys.version.split()[0], nx=ENGINE_VERSION, sha256_lf={
        p: hashlib.sha256((ROOT / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in paths})


def interactive(book, save_as):
    """Small local workbench. Only an explicit, new destination is written."""
    print(book.report()["question"])
    print("tell ID TEXT | correct ID NEW_ID TEXT | retract ID | reload | show | quit")
    print("Current answer:", book.report()["result"]["answer"])
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if line == "quit":
            break
        if line == "show":
            report = book.report()
            print(report["result"])
            for source in report["active"]:
                print(source["id"], source["text"], "->", source["nx"] or source["reason"])
            continue
        try:
            op = line.split()[0]
            args = {"tell": ["id", "text"], "correct": ["id", "new_id", "text"],
                    "retract": ["id"], "reload": []}.get(op)
            require(args is not None, "unknown command")
            parts = line.split(maxsplit=len(args))
            require(len(parts) == len(args) + 1 and (op != "reload" or line == op)
                    and (op != "retract" or len(line.split()) == 2), "command arguments")
            row = book.apply(dict(zip(["op"] + args, parts)))
            print(f"{row['answer']} ({row['change']})   sources={row['sources']}   review={row['blocked']}")
        except ValueError as exc:
            print("Edit rejected. History unchanged.", exc)
    if save_as:
        with save_as.open("x", encoding="utf-8") as out:
            out.write(book.dumps() + "\n")
        print("History saved to", save_as)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--jsonl", action="store_true")
    mode.add_argument("--ask", metavar="QUESTION", help="start a local session")
    mode.add_argument("--resume", type=Path, help="restore a local session")
    parser.add_argument("--save-as", type=Path, help="save the journal on quit to a new file")
    parser.add_argument("--explain", action="store_true", help="include sources and proof packets")
    args = parser.parse_args()
    if args.explain and not args.jsonl:
        parser.error("--explain requires --jsonl")
    if args.ask is not None or args.resume is not None:
        try:
            if args.save_as and args.save_as.exists():
                parser.error("--save-as requires a new file")
            book = (RuleMemory(args.ask) if args.ask is not None else
                    RuleMemory.loads(args.resume.read_text(encoding="utf-8")))
            require(book._arm == "memory", "comparison journals cannot be resumed here")
            interactive(book, args.save_as)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    elif args.save_as:
        parser.error("--save-as requires --ask or --resume")
    elif args.dry_run:
        print(canonical(fingerprints()))
    elif args.jsonl:
        sys.stdin.reconfigure(encoding="utf-8-sig")
        sys.stdout.reconfigure(encoding="utf-8")
        for number, line in enumerate(sys.stdin, 1):
            try:
                result = compare(json.loads(line), args.explain)
            except (ValueError, RecursionError, TypeError):
                parser.error(f"invalid history or unverifiable proof on line {number}")
            print(canonical(result), flush=True)
    else:
        demo()


if __name__ == "__main__":
    main()
