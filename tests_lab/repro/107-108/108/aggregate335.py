import evaluate335 as e
import hashlib, json
from pathlib import Path


def summarize(key, replies):
    result=e.evaluate(key,replies)
    assert len(key)==48
    for g in e.GROUPS:
        by_family=[]
        for f in (1,2,3,4):
            ids=[i for i,row in enumerate(key) if row["group"]==g and row["family"]==f]
            assert len(ids)==4
            tally={a:sum(e.verdict(e.parse(key[i]["gold"],True),replies[i][a])=="exact" for i in ids) for a in "TFL"}
            by_family.append([tally["L"]-tally[arm] for arm in "TF"])
        for j,c in enumerate(["LT","LF"]):
            comp=result[g]["comparisons"][c]
            assert sum(v[j] for v in by_family)==comp["net"]
            assert sum(v[j]>0 for v in by_family)==comp["families_net_positive"]
        result[g]["family_nets_LT_LF"]=by_family
    for g in (*e.GROUPS,"all"):
        result[g]["comparisons"]={c:v for c,v in result[g]["comparisons"].items() if c in ("LT","LF")}
    return result

if __name__=="__main__":
    from test_evaluate335 import toy
    key,replies=toy()
    for r in key:
        r["family"]+=1
    s=summarize(key,replies)
    assert s["transfer"]["family_nets_LT_LF"]==[[2,2],[2,2],[2,2],[0,0]]
    print("ok")
