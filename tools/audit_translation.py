"""Check a verified NX proof against a second, source-only controlled reading.

One JSON object per line. Fields: source, program, optional claim and used.
One individual. Each English predicate is a single word identical to the NX
atom (regular class plurals on quantified subjects are singularized). No
lexicon or sentence alignment is supplied. The NX query itself is assumed.
Stable means the answer survived this reading, even if some clauses differ.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_proof import audit, require, statements  # noqa: E402


# Controlled English only. Refuse non-intersective modifiers and scope cues.
RESERVED = frozenset("""
a an the is are was were be been being have has had all every each any no if
then who that which when but and or nor either neither not never nothing only
unless except despite otherwise even necessarily possibly may might can must
should could would will shall should cannot without before after until later
always sometimes often usually ever very also most some few many several none
exactly other another at least more less both than still once now already
again too just so as since this these such those for from of in on by with to
under over into upon out around because while whether also where whenever
there they it he she his her their its everyone anyone someone somebody
everybody anybody whoever something anything everything nobody former
future previous potential possible alleged supposed fake false real almost
likely aspiring prospective purported probable temporary certain purportedly
""".split())
WORD = r"[a-z][a-z0-9_]*"
GENERIC = {"someone", "somebody", "something", "anybody", "anyone", "anything",
           "everybody", "everyone", "everything", "whoever"}
PRONOUNS = {"it", "he", "she", "they"}
QUANT = r"all|every|each|any|no"


def word(s):
    require(re.fullmatch(WORD, s) and s not in RESERVED, "unsupported_word")
    return s


def singular(s):
    if s == "people":
        return "person"
    if s.endswith("ies") and len(s) > 4:
        return s[:-3] + "y"
    if s.endswith(("ches", "shes", "xes", "sses", "zes")):
        return s[:-2]
    if s.endswith("s") and not s.endswith(("ss", "us", "is")):
        return s[:-1]
    return s


def noun(s, plural=False):
    """In this fragment one optional intersective adjective modifies a class."""
    tokens = re.sub(r"^(?:an? |the )", "", s).split()
    require(1 <= len(tokens) <= 2, "noun_phrase")
    if plural:
        tokens[-1] = singular(tokens[-1])
    return tuple(word(w) for w in tokens)


def terms(s):
    # Explicit conjunction only. Never collapse an unread phrase to a single word.
    parts = re.split(r" (?:and|but) ", s)
    result = []
    for part in parts:
        part = re.sub(r"^(?:(?:who|which|that) )?(?:is|are) ", "", part)
        negative = part.startswith("not ")
        value = part[4:] if negative else part
        labels = noun(value) if re.match(r"an? ", value) else (word(value),)
        require(not negative or len(labels) == 1, "negated_conjunction")
        result.extend(("not " if negative else "") + x for x in labels)
    return tuple(result)


@dataclass(frozen=True)
class Clause:
    body: tuple
    head: str
    ident: str
    quote: str
    start: int

    def key(self):
        return frozenset(self.body), self.head

    def nx(self):
        return (" & ".join(self.body) + " => " if self.body else "") + self.head + "."


class Reader:
    """Consumes the source before seeing any NX symbols, query or proof."""

    def __init__(self):
        self.person = None
        self.line = 0

    def subject(self, name):
        if name in PRONOUNS:
            require(self.person is not None, "unbound_pronoun")
        else:
            require(re.fullmatch(r"[a-z][a-z0-9_]*", name) and name not in RESERVED,
                    "ambiguous_subject")
            require(self.person is None or self.person == name, "multiple_subjects")
            self.person = name

    def predication(self, s, *, antecedent=False, shared=False):
        match = re.fullmatch(r"(.+?) (?:is|are) (.+)", s)
        if not match:
            require(shared, "expected_predication")
            return terms(s)
        subject, rest = match.groups()
        prefix = ()
        if antecedent and re.match(r"an? ", subject):
            prefix = noun(subject)
        elif antecedent and subject in GENERIC:
            pass
        elif not (shared and subject in PRONOUNS):
            self.subject(subject)
        values = []
        for part in re.split(r" (?:and|but) ", rest):
            repeated = re.fullmatch(r"(\w+) (?:is|are) (.+)", part)
            if repeated:
                who, part = repeated.groups()
                require(who == subject or who in PRONOUNS, "multiple_subjects")
            values.extend(terms(part))
        return prefix + tuple(values)

    def sentence(self, s):
        # If ... then ...; also accept an explicit comma as the separator.
        if s.startswith("if "):
            parts = re.split(r"(?:, (?:then )?| then )", s[3:])
            require(len(parts) == 2, "conditional_boundary")
            body = self.predication(parts[0], antecedent=True)
            heads = self.predication(parts[1], shared=True)
            return body, heads
        if " if " in s:
            left, right = s.split(" if ", 1)
            heads = self.predication(left)
            return self.predication(right, antecedent=True, shared=True), heads

        quantifier = re.fullmatch(rf"({QUANT}) (.+)", s)
        generic = re.fullmatch(r"(anyone|everyone|whoever|everybody|anybody|anything|everything) (.+)", s)
        bare = re.fullmatch(r"([a-z]+(?: [a-z]+)?s) (?:who |that |which )?are (.+)", s)
        if not (quantifier or generic or bare):
            return (), self.predication(s)
        kind, phrase = quantifier.groups() if quantifier else (
            generic.groups() if generic else ("all", s))
        relative = re.fullmatch(r"(?:(.+?) )?(?:who|that|which) (.+)", phrase)
        if relative or kind in GENERIC:
            category, rest = relative.groups() if relative else (None, phrase)
            require(not (category and kind in GENERIC), "relative_subject")
            labels = noun(category, kind == "all") if category else ()
            rest = re.sub(r"^(?:is|are) ", "", rest)
            # Skip repeated copulas inside an explicit coordinated relative.
            boundary = next((m for m in re.finditer(r" (?:is|are) ", rest)
                             if not re.search(r"\b(?:and|but|who|that|which)$", rest[:m.start()])), None)
            require(boundary, "relative_clause")
            cond, head = rest[:boundary.start()], rest[boundary.end():]
            body = labels + terms(cond)
        else:
            split = re.fullmatch(r"(.+?) (?:is|are) (.+)", phrase)
            require(split, "category")
            cat, head = split.groups()
            body = noun(cat, kind == "all")
        heads = terms(head)
        if kind == "no":
            require(len(heads) == 1 and not heads[0].startswith("not "), "scope")
            heads = ("not " + heads[0],)
        return body, heads

    def read(self, text):
        require(isinstance(text, str) and 0 < len(text) <= 16000, "source_size")
        require(text.rstrip().endswith("."), "missing_period")
        clauses = []
        for self.line, m in enumerate(re.finditer(r"[^.]*\.", text), 1):
            raw = m.group()
            start = m.start() + len(raw) - len(raw.lstrip())
            quote = raw.strip()
            phrase = " ".join(quote[:-1].lower().split())
            require(re.fullmatch(r"[a-z0-9_ ,]+", phrase), "punctuation")
            require(not re.search(r"\b(?:no one|only if|not every|not all|if and only if)\b", phrase),
                    "scope")
            body, heads = self.sentence(phrase)
            for head in heads:
                require(head not in body, "tautology")
                clauses.append(Clause(tuple(dict.fromkeys(body)), head,
                                      f"t{self.line}", quote, start))
                require(len(clauses) <= 100, "source_limit")
        require(clauses, "empty_source")
        return clauses


def translation(text):
    clauses, query = [], None
    for sid, (_, raw) in statements(text).items():
        s = re.sub(r'\.\s*@\s*"[^"]*"$', ".", raw)
        require(s.endswith("."), "period")
        s = s[:-1].strip()
        if s.startswith("?"):
            query = s[1:].strip()
            require(re.fullmatch(r"(?:not )?" + WORD, query), "atomic_query")
            continue
        parts = re.split(r"\s*=>\s*", s)
        body, head = (() if len(parts) == 1 else tuple(re.split(r"\s*&\s*", parts[0]))), parts[-1]
        require(all(re.fullmatch(r"(?:not )?" + WORD, v) for v in (*body, head)), "bare_atoms")
        clauses.append(Clause(body, head, sid, raw, -1))
    require(query is not None, "missing_query")
    return clauses, query


def replay(clauses, query, claim, premise=None):
    rows = [c.nx() for c in clauses]
    if premise:
        rows.append(premise + ".")
    item = dict(program="\n".join(rows + ["? " + query + "."]), claim=claim,
                used=[f"s{i+1}" for i in range(len(rows))])
    result = audit(item)
    require(result["status"] != "unsupported", "replay_limit")
    return result


def compare(source, target, support):
    """Align only after both readings. Exact matches first, then subset edits.

    The independent verdict never depends on which pairing wins a tie.
    """
    src = list({c.key(): c for c in reversed(source)}.values())[::-1]
    dst = list({c.key(): c for c in reversed(target)}.values())[::-1]
    exact = {c.key() for c in src} & {c.key() for c in dst}
    src = [c for c in src if c.key() not in exact]
    dst = [c for c in dst if c.key() not in exact]
    pairs = []
    for c in src:
        choices = [d for d in dst if d.head == c.head and set(d.body) < set(c.body)]
        if choices:
            d = max(choices, key=lambda x: len(x.body))
            dst.remove(d)
            pairs.append((c, d, "missing_condition"))
        else:
            pairs.append((c, None, "missing_rule" if c.body else "missing_fact"))
    pairs.extend((None, d, "extra_translation") for d in dst)
    gaps = []
    for c, d, kind in pairs:
        missing = [v for v in c.body if v not in d.body] if c and d else []
        gaps.append(dict(kind=kind, source_id=c.ident if c else None,
                         quote=c.quote if c else None, start=c.start if c else None,
                         reading=c.nx() if c else None, translation=d.quote if d else None,
                         nx_id=d.ident if d else None, in_proof=bool(d and d.ident in support),
                         missing=missing))
    return gaps


def single_question(source, query, before, after, gaps):
    """Show an assumption only when that one confirmation restores the answer."""
    if before not in {"yes", "no"} or after != "unknown":
        return None
    tested = set()
    for gap in sorted(gaps, key=lambda x: not x["in_proof"]):
        for literal in gap["missing"]:
            if literal in tested or len(tested) >= 12:
                continue
            tested.add(literal)
            if literal.removeprefix("not ") == query.removeprefix("not "):
                continue
            if len(source) < 100 and replay(source, query, before, literal)["full"] == before:
                return dict(assumption=literal, if_confirmed=before, source_id=gap["source_id"])
    return None


def inspect(item):
    result = dict(status="review", before=None, after=None, gaps=[], witness=None,
                  question=None, source_support=[], source_program=None)
    reader = Reader()
    reading = False
    try:
        require(isinstance(item, dict), "invalid_input")
        first = audit(item)
        result["before"] = first["full"]
        result["proof_status"] = first["status"]
        if first["status"] != "verified":
            result.update(status="invalid_proof", reason=first.get("reason", first["status"]))
            return result
        result["support"] = first["support"] or []
        require(not item.get("omit"), "supply_active_program")
        # No NX argument, mapping or target answer is passed to the reader.
        reading = True
        source = reader.read(item["source"])
        reading = False
        target, query = translation(item["program"])
        def vocabulary(clauses):
            return {v.removeprefix("not ") for c in clauses for v in (*c.body, c.head)}

        # A renamed or opaque target could simply use a different codebook.
        # Do not present a lexical mismatch as evidence against a proof.
        require(vocabulary(target) <= vocabulary(source), "unaligned_vocabulary")
        initial = first["full"]
        check = replay(source, query, initial)
        final = check["full"]
        gaps = compare(source, target, result["support"])
        probe = single_question(source, query, initial, final, gaps)
        witness = check["countermodel"]
        if witness is not None:
            # Complete absent target atoms arbitrarily for display.
            for c in target:
                for lit in (*c.body, c.head):
                    witness.setdefault(lit.removeprefix("not "), False)
        result.update(status="fragile" if initial != final else "stable", after=final, gaps=gaps,
                      person=reader.person, query=query, witness=witness, question=probe,
                      source_support=list(dict.fromkeys(source[int(k[1:])-1].ident
                                                        for k in check["support"] or [])),
                      source_program="\n".join([c.nx() for c in source] + ["? " + query + "."]))
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError) as exc:
        result["reason"] = str(exc) if isinstance(exc, ValueError) else "invalid_input"
        if reading and reader.line:
            result["unread_sentence"] = reader.line
    return result


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8-sig")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except (ValueError, RecursionError):
            request = {}
        print(json.dumps(inspect(request)), flush=True)
