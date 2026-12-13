"""Logbook 213: two compatible bearers (source, intermediate) on hand-written pairs; order of the candidates reversed."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from grandnexus.memory import path_mining as PM  # noqa: E402

rule = {"body": ("mentor", PM.FWD, "help", PM.FWD), "target": "advise"}
cands = [{"role": r, "attr": "A", "admitted": "pilot", "excluded": "baker", "separation": 0.5,
          "rate_admitted": 0.7, "rate_excluded": 0.1} for r in ("x", "y")]
idx = PM.LinkIndex([("mentor", "ann", "sam"), ("help", "sam", "zoe"),      # ann pilot, sam pilot: both say yes
                    ("mentor", "bea", "pia"), ("help", "pia", "zoe"),      # bea pilot, pia baker: source yes, intermediate no
                    ("mentor", "cid", "pia"), ("help", "pia", "max")])     # cid baker, pia baker: both say no
attrs = {"ann": {"A": "pilot"}, "sam": {"A": "pilot"}, "bea": {"A": "pilot"}, "pia": {"A": "baker"}, "cid": {"A": "baker"}}
d = PM.bearer_decide_all(idx, attrs, rule, cands)
assert d[("ann", "zoe")]["conjecture"] and d[("ann", "zoe")]["bearer"] == "undetermined" and d[("ann", "zoe")]["cite"] == ["sam"]
b = d[("bea", "zoe")]
assert not b["conjecture"] and b["bearer"] == "ambiguous" and b["observation"]["pair"] == ("bea", "max")   # another diverging pair
assert b["observation"]["yes_predicted_by"] == ["source (A: pilot)"] and "x7.0" in b["observation"]["if_yes"]
assert not d[("cid", "max")]["conjecture"] and d[("cid", "max")]["bearer"] == "undetermined"
rev = PM.bearer_decide_all(idx, attrs, rule, list(reversed(cands)))
canon = lambda D: sorted((p, json.dumps(x, sort_keys=True, default=str)) for p, x in D.items())  # noqa: E731
assert canon(d) == canon(rev), "order of the candidates must not matter"
one = PM.bearer_decide_all(idx, attrs, rule, cands[:1])                   # a single bearer = n°208's decision
ref = PM.bearer_decide(idx, attrs, dict(rule, role="x", attr="A", admitted="pilot", excluded="baker"))
assert {p: (x["conjecture"], x["cite"], x["reason"]) for p, x in one.items()} == \
       {p: (x["conjecture"], x["cite"], x["reason"]) for p, x in ref.items()}
print("ALL OK")
