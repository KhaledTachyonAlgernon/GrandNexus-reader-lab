#!/usr/bin/env python3
"""Freeze signed retrieval controls or audit a pinned GrandNexus, without any API."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import socket
import sys
import time
from types import SimpleNamespace

BASE_COMMIT = "bc5b6ccdc748688727de07c5323a87193287318a"
ORIGINAL_SHA = "2f2964b9ace413eab4701b65d6489fc6ea1a9129b4690f2b358dcee72dc92e02"
ORIGINAL = "GrandNexus_Labyrinthe_Cas.json"
EXTENSION = "GrandNexus_Memoire_Extension.json"
EXTENSION_SHA = "89aa1d7a21fb30c02e7eefd194395fb38f3235b70149e80297424c59d826225d"
ROLES = ("baker pilot sailor mason builder weaver actor singer dancer farmer "
         "brewer miner hunter cleaner printer vendor porter tailor potter spinner "
         "swimmer runner hiker cyclist banker broker guide painter gardener clerk").split()


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flip(lit):
    return lit[1:] if lit.startswith("~") else "~" + lit


def fact(person, role):
    return ("fact", person, role)


def rule(a, b):
    return ("rule", (a,), b)


def render_supplement():
    for seed, person in [(5, "Ada"), (11, "Mira")]:
        rng = random.Random(seed)
        start, a, b, c, d, q, dead, tag, aux, far, *long = rng.sample(ROLES, 22)
        other = "Robin"
        base = [fact(person, start), fact(other, dead), rule(dead, q)]
        def pair(kind, extra, remove, intact, broken, grammar=True):
            rows = base + extra
            order = list(range(len(rows)))
            rng.shuffle(order)
            drop = len(base) + remove
            for cut, expected in [(False, intact), (True, broken)]:
                yield {"id": f"s{seed}-{kind}-{'cut' if cut else 'intact'}",
                       "seed": seed, "family": kind, "grammar": grammar,
                       "person": person, "category": q, "remove": rows[drop],
                       "rows": [rows[i] for i in order if not cut or i != drop],
                       "expected": expected}
        # A => not B, B => ... cannot fake a forward route to A.
        yield from pair("contra_longue",
            [rule(start,a),rule(a,b),rule(b,c),rule(c,d),rule(q,"~"+d)],
            2, "no", "unknown")
        # Signed literal in a rule body: the NX reader receives this fixture.
        yield from pair("negation_intermediaire",
            [rule(start,a),rule(a,"~"+b),rule("~"+b,c),rule(c,q)],
            1, "yes", "unknown", False)
        yield from pair("cycle_ancre",
            [rule(start,a),rule(a,b),rule(b,a),rule(b,c),rule(c,q)],
            0, "yes", "unknown")
        yield from pair("cycle_sans_ancre",
            [rule(a,b),rule(b,a),rule(b,q)], 1, "unknown", "unknown")
        yield from pair("preuve_alternative",
            [rule(start,a),rule(a,q),rule(start,b),rule(b,c),rule(c,d),rule(d,q)],
            1, "yes", "yes")
        yield from pair("preuves_opposees",
            [rule(start,a),rule(a,b),rule(b,q),rule(start,c),rule(c,d),rule(d,"~"+q)],
            2, "contradictory", "no")
        # Full-input engine treats even a disconnected contradiction as contradictory.
        yield from pair("conflit_global",
            [rule(start,a),rule(a,q),fact(other,far),fact(other,"~"+far)],
            3, "contradictory", "yes")
        yield from pair("conjonction",
            [rule(start,a),rule(start,b),("rule",(a,b),c),rule(c,q)],
            1, "yes", "unknown", False)
        for n in (0, 64, 512):
            # Half the distractors are in offshoots reached from the subject;
            # the other half are statements about a different subject.
            noise = ["extra" + "".join(chr(97+(i//p)%26) for p in (676,26,1)) + "k" for i in range(n)]
            common = [fact(person, start)] + [rule(x,y) for x,y in
                      zip([start]+long[:11], long[:11]+[q])]
            extra = [rule(start,x) if i % 2 else fact(other,x) for i,x in enumerate(noise)]
            rows = common + extra
            rng.shuffle(rows)
            yield {"id": f"s{seed}-cout-{n}", "seed": seed, "family": "cout",
                   "noise": n, "grammar": True, "person": person, "category": q,
                   "rows": rows, "expected": "yes", "proof_size": 13}


def given(path):
    assert sha(path / ORIGINAL) == ORIGINAL_SHA, "Original pilot hash changed"
    for old in json.loads((path / ORIGINAL).read_text(encoding="utf-8")):
        old["rows"] = [fact(a,b) if op == "fact" else rule(a,b if op == "+" else "~"+b)
                       for op,a,b in old["rows"]]
        old["grammar"], old["family"] = True, "pilote_96"
        yield old


def ground_clauses(rows, person):
    people = {a for op,a,b in rows if op == "fact"} | {person}
    def prop(p, r):
        return ("~" if r.startswith("~") else "") + p.lower() + ":" + r.lstrip("~")
    clauses = []
    for op,a,b in rows:
        if op == "fact":
            clauses.append((prop(a,b),))
        else:
            for p in sorted(people):
                clauses.append(tuple(flip(prop(p,x)) for x in a) + (prop(p,b),))
    return clauses


def sat(clauses):
    """Standard DPLL, independent of the GrandNexus engine and retrieval."""
    clauses = [frozenset(c) for c in clauses if not any(flip(x) in c for x in c)]
    while clauses:
        if any(not c for c in clauses):
            return False
        units = {next(iter(c)) for c in clauses if len(c) == 1}
        if not units:
            test = min(min(clauses, key=len))
            return sat(clauses + [(test,)]) or sat(clauses + [(flip(test),)])
        if any(flip(x) in units for x in units):
            return False
        neg = {flip(x) for x in units}
        clauses = [c - neg for c in clauses if c.isdisjoint(units)]
    return True


def oracle(rows, person, target):
    clauses = ground_clauses(rows, person)
    goal = person.lower() + ":" + target
    if not sat(clauses):
        return "contradictory"
    if not sat(clauses + [(flip(goal),)]):
        return "yes"
    if not sat(clauses + [(goal,)]):
        return "no"
    return "unknown"


def noun(lit, who):
    return ("not " if lit.startswith("~") else "") + lit.lstrip("~") + "(" + who + ")"


def nx(row):
    op, a, b = row
    if op == "fact":
        return noun(b, a.lower()) + "."
    return " & ".join(noun(x, "V") for x in a) + " => " + noun(b, "V") + "."


def english(row):
    def article(role):
        return "an" if role[0] in "aeiou" else "a"
    op, a, b = row
    target = b.lstrip("~")
    if op == "fact":
        return f"{a} is {'not ' if b.startswith('~') else ''}{article(target)} {target}."
    if len(a) != 1 or a[0].startswith("~"):
        return nx(row)
    return f"{'No' if b.startswith('~') else 'Every'} {a[0]} is {article(target)} {target}."


def offline(*args, **kwargs):
    raise RuntimeError("Network disabled by the test harness")


def check_proof(case, used, rows, expected):
    assert used <= set(rows), case["id"]
    if expected == "unknown":
        assert not used, case["id"]
    else:
        assert used and oracle(list(used),case["person"],case["category"]) == expected, case["id"]


def run_case(case, LivingMemory, verdict_support, parse, decide):
    rows = [(op, a if op == "fact" else tuple(a), b) for op,a,b in case["rows"]]
    person, target, expected = (case[k] for k in ("person","category","expected"))
    if oracle(rows,person,target) != expected:
        raise AssertionError((case["id"], "oracle"))
    support_by_route, record = {}, {"id":case["id"],"expected":expected,"size":len(rows)}
    a = nx if not case["grammar"] else english
    sources = [a(r) for r in rows]
    question = case.get("question", f"Is {person} {'an' if target[0] in 'aeiou' else 'a'} {target}?")
    if case["grammar"]:
        lm = LivingMemory(reader="grammar")
        for sent in sources:
            assert lm.tell(sent) == 1, (case["id"],sent)
        goal = f"is({person.lower()},{target})"
        assert lm.extractor.extract(question).goals == [goal], case["id"]
        for i, ((op, x, y), stored) in enumerate(zip(rows,lm.lab.items)):
            tgt = ("not " if y.startswith("~") else "") + y.lstrip("~")
            if op == "fact":
                assert stored == ("fact",("not " if y.startswith("~") else "") +
                                  f"is({x.lower()},{y.lstrip('~')})"), (case["id"],i,stored)
            else:
                assert stored[:3] == ("univ",x[0],y.lstrip("~")), (case["id"],i,stored)
                assert stored[3].negated == tgt.startswith("not "), (case["id"],i,stored)
        out = lm.ask(question,detail=True)
        ans, used = verdict_support(list(lm.lab.items), goal)
        assert ans == expected,(case["id"],"full_grammar",ans)
        check_proof(case,{rows[i] for i in used},rows,ans)
        record["grammar"] = {"current":out["answer"],"selected":out["facts"],"full":ans,"full_proof_size":len(used)}
        support_by_route["grammar"] = sorted(i+1 for i in used)
    nx_memory = LivingMemory(reader="translator",translator=SimpleNamespace(require_anchor=False))
    nx_memory.new_session()
    nx_lines = [nx(r) for r in rows]
    for sent,line in zip(sources,nx_lines):
        p = parse(line)
        assert not p.rejections and len(p.facts)+len(p.rules) == 1, (case["id"], line)
        nx_memory._store_program(sent,line,p)
    goal_line = "? " + noun(target,person.lower()) + "."
    goal_prog = parse(goal_line)
    assert goal_prog.questions and not goal_prog.rejections
    ans,n,goal,lines = nx_memory.mem.decide_goal(goal_prog,detail=True)
    full = decide(parse("\n".join(nx_lines + [goal_line])),use_knowledge=False)
    assert full.answer == expected,(case["id"],"full_nx",full.answer)
    used = {int(i[1:])-1 for i in full.used if i.startswith("s") and i[1:].isdigit()}
    check_proof(case,{rows[i] for i in used},rows,expected)
    support_by_route["nx"] = sorted(i+1 for i in used)
    record["nx"] = {"current":ans,"selected":n,"actually_forwarded":len(lines),
                    "full":full.answer,"full_proof_size":len(used)}
    record["full_support_lines"] = support_by_route
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["freeze","baseline"])
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--dir", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    base = args.dir
    original = list(given(base))
    ext = list(render_supplement())
    assert len(original) == 96 and len(ext) == 38
    assert len({c["id"] for c in original + ext}) == 134
    if args.mode == "freeze":
        assert not (base / EXTENSION).exists(), "Do not replace frozen cases"
        dump(base / EXTENSION, ext)
        print(sha(base / EXTENSION))
        return
    assert args.repo and base.joinpath(EXTENSION).is_file()
    assert sha(base / EXTENSION) == EXTENSION_SHA, "Frozen extension hash changed"
    frozen = json.loads(base.joinpath(EXTENSION).read_text(encoding="utf-8"))
    assert frozen == json.loads(json.dumps(ext)), "Supplement differs from the frozen generator"
    sys.path.insert(0,str(args.repo.resolve()))
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = offline
    from grandnexus.cognition.living import LivingMemory
    from grandnexus.memory.living import verdict_support
    from grandnexus.nexus_logic import parse, decide
    t = time.perf_counter()
    results = [run_case(c,LivingMemory,verdict_support,parse,decide) for c in original + frozen]
    by_route = {k:dict(Counter("ok" if r[k]["current"] == r["expected"] else
                              f"{r['expected']}->{r[k]['current']}" for r in results if k in r))
                for k in ("grammar","nx")}
    payload = {"reference_commit":BASE_COMMIT,"original_sha256":sha(base / ORIGINAL),
               "extension_sha256":sha(base / EXTENSION),"n":len(results),
               "seconds":round(time.perf_counter()-t,3),"current":by_route,"rows":results}
    dump(base / "GrandNexus_Memoire_Baseline.json",payload)
    print(json.dumps({k:v for k,v in payload.items() if k != "rows"},indent=2))


if __name__ == "__main__":
    main()
