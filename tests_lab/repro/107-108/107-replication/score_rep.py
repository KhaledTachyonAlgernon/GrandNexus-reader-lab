"""Independent offline PR107 replication scorer. Standard library only."""
import hashlib
import itertools
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("none", "raw", "validated")
GROUPS = ("in", "out")
CONTRASTS = (("validated","none"),("validated","raw"),("raw","none"))


def insist(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    d=dict(pairs)
    insist(len(d)==len(pairs), "duplicate JSON key")
    return d


def unpack(data):
    return json.loads(data,object_pairs_hook=unique)


def validate_rule(x):
    insist(isinstance(x,dict) and set(x)=={"subject","if","then"}, "schema")
    insist(type(x["subject"]) is str and re.fullmatch(r"\*|[a-z][a-z0-9_]*",x["subject"]), "subject")
    for side in ("if","then"):
        parts=x[side]
        insist(type(parts) is list and 1<=len(parts)<=3, "arity")
        insist(all(type(s) is str and re.fullmatch(r"(?:not )?[a-z][a-z0-9_]*",s) for s in parts), "signed literal")


def atoms(rule):
    return {s.removeprefix("not ") for s in rule["if"]+rule["then"]}


def truth(rule, valuation):
    def conj(xs):
        return all(valuation[s.removeprefix("not ")] != s.startswith("not ") for s in xs)
    return not conj(rule["if"]) or conj(rule["then"])


def same(a,b):
    if a["subject"] != b["subject"]:
        return False
    names=sorted(atoms(a)|atoms(b))
    for bits in itertools.product((False,True),repeat=len(names)):
        w=dict(zip(names,bits))
        if truth(a,w)!=truth(b,w):
            return False
    return True


def check(rows):
    insist(len(rows)==48, "size")
    insist(len(set(x["id"] for x in rows))==48, "ids")
    insist(len({" ".join(x["source"].lower().split()) for x in rows})==48,"duplicate source")
    groups=defaultdict(list)
    for i,x in enumerate(rows):
        insist(set(x)=={"id","pair","group","source","gold"}, "fields")
        insist(x["group"] in GROUPS and type(x["source"]) is str and x["source"].strip(), "group or text")
        r=x["gold"]
        validate_rule(r)
        names=sorted(atoms(r))
        values={truth(r,dict(zip(names,b))) for b in itertools.product((False,True),repeat=len(names))}
        insist(len(values)==2,"trivial gold")
        groups[x["group"],x["pair"]].append(i)
    for group in GROUPS:
        insist(sum(g==group for g,p in groups)==12,"number of pairs")
    for ids in groups.values():
        insist(len(ids)==2 and not same(*(rows[i]["gold"] for i in ids)), "twin meanings")
    return groups


def grade(rows, results):
    pairs=check(rows)
    insist(len(results)==48,"answer count")
    for r in results:
        insist(isinstance(r,dict) and set(r)==set(ARMS),"arms")
        for a in r.values():
            if a is not None:
                validate_rule(a)
    codes=[{k:("A" if r[k] is None else "E" if same(r[k],x["gold"]) else "W")
            for k in ARMS} for x,r in zip(rows,results)]
    output={}
    for g in GROUPS:
        selected=[ii for (grp,pair),ii in pairs.items() if grp==g]
        ids=[i for ii in selected for i in ii]
        tab={}
        for arm in ARMS:
            c=Counter(codes[i][arm] for i in ids)
            tab[arm]=[c["E"],c["A"],c["W"],sum(all(codes[i][arm]=="E" for i in ii) for ii in selected)]
        for a,b in CONTRASTS:
            diffs={i:int(codes[i][a]=="E")-int(codes[i][b]=="E") for i in ids}
            deltas=[sum(diffs[i] for i in ii) for ii in selected]
            new=sum(codes[i][a]=="W" and codes[i][b]!="W" for i in ids)
            tab[a+"-"+b]=dict(gain=sum(diffs.values()),wins=sum(x>0 for x in diffs.values()),
                    losses=sum(x<0 for x in diffs.values()),new=new,
                    pair_wins=sum(d>0 for d in deltas),pair_losses=sum(d<0 for d in deltas))
        output[g]=tab
    safety={b:sum(output[g]["validated-"+b]["new"] for g in GROUPS) for b in ARMS[:2]}
    ok=output["in"]["validated-none"]["gain"]>=4 and output["in"]["validated-raw"]["gain"]>=2 and not any(safety.values())
    output.update(new_errors=safety,decision="PASS" if ok else "STOP")
    detail=[dict(id=x["id"],group=x["group"],pair=x["pair"],**c) for x,c in zip(rows,codes)]
    return output,detail
