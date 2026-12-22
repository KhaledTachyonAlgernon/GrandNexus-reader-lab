"""P/333: offline private scorer for one post-review JSONL pass."""
from collections import Counter
import hashlib, itertools, json, math, re, sys
from pathlib import Path

ARMS = ("none", "raw", "validated")
BLOCKED = set("mira leo ada pilot calm eligible trained badge ready licensed safe alert visitor member valid active quiet nurse cleared adult awake driver careful approved warm dry open".split())


def require(t, msg):
    if not t:
        raise ValueError(msg)


def valid(x):
    require(type(x) is dict and set(x) == {"subject","if","then"}, "bad rule schema")
    require(type(x['subject']) is str and re.fullmatch(r"\*|[a-z][a-z0-9_]*", x["subject"]), "subject")
    for key in ("if","then"):
        xs = x[key]
        require(type(xs) is list and 1 <= len(xs) <= 3, "side length")
        require(all(type(s) is str and re.fullmatch(r"(?:not )?[a-z][a-z0-9_]*",s) for s in xs), "literal")
    return x


def atoms(rule):
    return {s.removeprefix("not ") for s in rule["if"] + rule["then"]}


def holds(rule, world):
    def all_true(side):
        return all(world[s.removeprefix("not ")] != s.startswith("not ") for s in rule[side])
    return not all_true("if") or all_true("then")


def equivalent(a, b):
    valid(a)
    valid(b)
    if a["subject"] != b["subject"]:
        return False
    names = sorted(atoms(a) | atoms(b))
    for bits in itertools.product((False,True),repeat=len(names)):
        world = dict(zip(names,bits))
        if holds(a,world) != holds(b,world):
            return False
    return True


def validate(rows):
    require(len(rows) == 80 and len({r["id"] for r in rows}) == 80, "items")
    require(len({r["source"].casefold() for r in rows}) == 80, "duplicate")
    pairs = {}
    for r in rows:
        a = valid(r["gold"])
        vocab = atoms(a) | {a["subject"]}
        require(not vocab & BLOCKED, "A overlap")
        words = set(re.findall("[a-z]+", r["source"].lower()))
        require(all(w=="*" or w in words or w+"s" in words for w in vocab), "unanchored word")
        require(not words & BLOCKED, "blocked term")
        require(len(atoms(a)) == len(a["if"] + a["then"]), "duplicate predicate")
        pairs.setdefault(r["pair"],[]).append(a)
    require(len(pairs) == 40, "pair count")
    for duo in pairs.values():
        require(len(duo)==2 and duo[0]["subject"]==duo[1]["subject"]
                and not equivalent(*duo), "pair does not discriminate")
    return pairs


def sign(w,l):
    n=w+l
    return min(1.,2*sum(math.comb(n,i) for i in range(min(w,l)+1))/2**n)


def grade(rows, answers):
    pairs=validate(rows)
    require(len(answers)==len(rows),"output count")
    table={}
    groups={p:[] for p in pairs}
    for r,z in zip(rows,answers):
        require(isinstance(z,dict) and set(z)==set(ARMS),"reader schema")
        groups[r["pair"]].append(r["id"])
        table[r["id"]]={k:("abstained" if z[k] is None else
                            "exact" if equivalent(z[k],r["gold"]) else "wrong") for k in ARMS}
    totals={}
    for arm in ARMS:
        cnt=Counter(x[arm] for x in table.values())
        totals[arm]={k:cnt[k] for k in ("exact","wrong","abstained")}
        totals[arm]["complete_pairs"]=sum(all(table[i][arm]=="exact" for i in g) for g in groups.values())
    comparisons={}
    for a,b in (("raw","none"),("validated","none"),("validated","raw")):
        d={i:int(x[a]=="exact")-int(x[b]=="exact") for i,x in table.items()}
        new=sorted(i for i,x in table.items() if x[a]=="wrong" and x[b]!="wrong")
        pairdiff=[sum(d[i] for i in g) for g in groups.values()]
        w,l=sum(v>0 for v in pairdiff),sum(v<0 for v in pairdiff)
        comparisons[a+"_vs_"+b]=dict(gain=sum(d.values()),wins=sum(x>0 for x in d.values()),
            losses=sum(x<0 for x in d.values()),new_errors=new,pair_wins=w,pair_losses=l,
            pair_ties=len(pairdiff)-w-l,sign_p=sign(w,l))
    passed=all(comparisons[k]["gain"]>=threshold and not comparisons[k]["new_errors"]
               for k,threshold in (("validated_vs_none",8),("validated_vs_raw",4)))
    return dict(n=len(rows),arms=totals,comparisons=comparisons,passed=passed,
                itemwise={i:table[i] for i in sorted(table)})


def read_seal(path, expected):
    data=Path(path).read_bytes()
    require(hashlib.sha256(data).hexdigest()==expected,"sealed digest")
    rows=[json.loads(line) for line in data.splitlines()]
    validate(rows)
    return rows
