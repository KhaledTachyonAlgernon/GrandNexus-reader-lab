"""Independent offline evaluation. Only reads files. Does not import or call any reader."""
import argparse
import hashlib
import itertools
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ARMS = "ZTFL"
GROUPS = ("anchor", "transfer", "diagnostic")
PAIRS = ("LT", "LF", "LZ", "FT", "FZ", "TZ")
LIMITS = dict(anchor=12, gain=6, families=3, pairs=3, errors=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strict_dict(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate JSON key")
    return dict(pairs)


def jsonlines(raw, size):
    lines = raw.decode("utf-8").splitlines()
    require(len(lines) == size, "unexpected JSONL row count")
    result = []
    for i, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=strict_dict)
            require(type(row) is dict, "row must be an object")
        except ValueError:
            raise ValueError(f"invalid JSONL at row {i}") from None
        result.append(row)
    return result


def parse(obj, gold=False):
    require(type(obj) is dict and set(obj) == {"subject", "if", "then"}, "rule structure")
    require(type(obj["subject"]) is str and obj["subject"].strip(), "bad subject")
    if gold:
        require(obj["subject"] == "*", "non-generic gold")
    sides = []
    for field in ("if", "then"):
        parts = obj[field]
        require(type(parts) is list and parts, "invalid literal list")
        if gold:
            require(len(parts) == 1, "gold arity")
        side = []
        for term in parts:
            require(type(term) is str and re.fullmatch(r"(?:not )?[a-z]+", term), "bad literal")
            side.append((term.removeprefix("not "), not term.startswith("not ")))
        sides.append(tuple(side))
    rule = obj["subject"], *sides
    if gold:
        require(len(atoms(rule)) == 2, "gold predicates must differ")
    return rule


def atoms(rule):
    return {p for side in rule[1:] for p, _ in side}


def holds(rule, valuation):
    def conjunction(side):
        return all(valuation[p] == sign for p, sign in side)
    return not conjunction(rule[1]) or conjunction(rule[2])


def equivalent(a, b):
    if a[0] != b[0]:
        return False
    vocabulary = sorted(atoms(a) | atoms(b))
    for bits in itertools.product((False, True), repeat=len(vocabulary)):
        valuation = dict(zip(vocabulary, bits))
        if holds(a, valuation) != holds(b, valuation):
            return False
    return True


def verdict(gold, response):
    if response is None:
        return "abstain"
    return "exact" if equivalent(gold, parse(response)) else "error"


def check_surface(source, predicates):
    require(type(source) is str and re.fullmatch(r"[A-Za-z ,]+\.?", source), "source format")
    tokens = re.findall(r"[a-z]+|,", source.lower())
    words = [token for token in tokens if token != ","]
    require(3 <= len(tokens) <= 48, "source token count")
    require(len(predicates) == 2 and all(words.count(p) == 1 for p in predicates), "source predicates")
    i, j = (words.index(p) for p in predicates)
    require(abs(i-j) >= 2, "adjacent predicates")
    return tuple(tokens), set(words) - predicates


def preflight(lessons, key):
    require(len(lessons) == 24 and len(key) == 48, "bad corpus size")
    seen, a_vocab, b_vocab, frames = set(), set(), set(), set()

    def register(row, names, vocabulary):
        tokens, context = check_surface(row["source"], names)
        require(tokens not in seen, "duplicate source")
        seen.add(tokens)
        vocabulary.update(names)
        frames.update(context)

    for row in lessons:
        require(set(row) == {"source", "confirmed"}, "lesson fields")
        match = re.fullmatch(r"If someone is (?:not )?([a-z]+) then they are (?:not )?([a-z]+)\.",
                             row["confirmed"])
        require(match is not None, "lesson target format")
        register(row, set(match.groups()), a_vocab)
    for row in key:
        require(set(row) == {"source", "group", "family", "pair", "gold"}, "key fields")
        register(row, atoms(parse(row["gold"], gold=True)), b_vocab)
    require(not a_vocab & b_vocab, "predicate overlap A/B")
    require(not (a_vocab | b_vocab) & frames, "predicate used in frame")
    return validate_pairs(key)


def validate_pairs(key):
    buckets = defaultdict(list)
    families = set()
    for i, row in enumerate(key):
        g, f, p = (row[k] for k in ("group", "family", "pair"))
        require(g in GROUPS and all(type(x) in (str, int) and x != "" for x in (f, p)), "invalid stratum")
        families.add(f)
        buckets[g, f, p].append(i)
    require(len(families) == 4, "family count")
    for g, f in itertools.product(GROUPS, families):
        require(sum(k[:2] == (g, f) for k in buckets) == 2, "pair balance")
    gold = [parse(row["gold"], gold=True) for row in key]
    for pair in buckets.values():
        require(len(pair) == 2, "pair size")
        a, b = map(gold.__getitem__, pair)
        require(atoms(a) == atoms(b) and not equivalent(a, b), "invalid semantic contrast")
    return gold, buckets


def sign_test(wins, losses):
    n = wins + losses
    if not n:
        return None  # all tied, no information
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def compare(states, pairs, left, right):
    def delta(i):
        return int(states[i][left] == "exact") - int(states[i][right] == "exact")
    ids = [i for pair in pairs.values() for i in pair]
    changes = [delta(i) for i in ids]
    family_net = defaultdict(int)
    family_gains = set()
    pair_changes = []
    for (_, f, _), pair in pairs.items():
        d = sum(delta(i) for i in pair)
        family_net[f] += d
        if any(delta(i) > 0 for i in pair):
            family_gains.add(f)
        pair_changes.append(d)
    w, l = sum(d > 0 for d in pair_changes), sum(d < 0 for d in pair_changes)
    return dict(gains=changes.count(1), losses=changes.count(-1), net=sum(changes),
                families_net_positive=sum(d > 0 for d in family_net.values()),
                families_any_gain=len(family_gains),
                new_errors=sum(states[i][left] == "error" and states[i][right] != "error" for i in ids),
                pairs_won=w, pairs_lost=l, pairs_tied=len(pairs)-w-l, p_sign_two_sided=sign_test(w, l))


def evaluate(key, replies):
    gold, index = validate_pairs(key)
    require(len(key) == len(replies) == 48, "unexpected prediction count")
    states = []
    for i, (truth, obj) in enumerate(zip(gold, replies), 1):
        require(type(obj) is dict and set(obj) == set(ARMS), f"arm mismatch at row {i}")
        states.append({arm: verdict(truth, obj[arm]) for arm in ARMS})
    result = {}
    for group in (*GROUPS, "all"):
        pairs = {k: v for k, v in index.items() if group == "all" or k[0] == group}
        rows = [i for pair in pairs.values() for i in pair]
        arms = {}
        for arm in ARMS:
            values = [states[i][arm] for i in rows]
            arms[arm] = dict(exact=values.count("exact"), abstain=values.count("abstain"),
                             errors=values.count("error"),
                             pairs_exact=sum(all(states[i][arm] == "exact" for i in p) for p in pairs.values()))
        result[group] = dict(arms=arms, comparisons={ab: compare(states, pairs, *ab) for ab in PAIRS})
    transfer = result["transfer"]
    lt = transfer["comparisons"]["LT"]
    observed = dict(anchor=result["anchor"]["arms"]["L"]["exact"], gain=lt["net"],
                    families=lt["families_net_positive"], pairs=transfer["arms"]["L"]["pairs_exact"],
                    errors=result["all"]["arms"]["L"]["errors"])
    result["observed"] = observed
    result["thresholds"] = LIMITS
    result["decision"] = "PASS" if all(observed[k] == v if k == "errors" else observed[k] >= v
                                      for k, v in LIMITS.items()) else "STOP"
    return result


def seal(a, b):
    h = hashlib.sha256(b"335/A+B/v1\0")
    for payload in (a, b):
        h.update(len(payload).to_bytes(8, "big"))
        h.update(payload)
    return h.hexdigest()


def stdin_bytes(key):
    return b"".join((json.dumps({"source": row["source"]}, separators=(",", ":"))+"\n").encode("ascii")
                    for row in key)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lessons", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--replies", type=Path)
    parser.add_argument("--seal")
    args = parser.parse_args()
    a, b = args.lessons.read_bytes(), args.key.read_bytes()
    lessons, key = jsonlines(a, 24), jsonlines(b, 48)
    preflight(lessons, key)
    digest = seal(a, b)
    result = {"sha256": digest, "stdin_sha256": hashlib.sha256(stdin_bytes(key)).hexdigest()}
    if args.replies is not None:
        require(args.seal == digest, "missing or mismatched seal")
        raw = args.replies.read_bytes()
        result["replies_sha256"] = hashlib.sha256(raw).hexdigest()
        result["scores"] = evaluate(key, jsonlines(raw, 48))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError) as exc:
        raise SystemExit(f"NON CONCLUANT: {exc}") from None
