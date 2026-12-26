"""Strong-witness comparison at equal budget (laboratory, offline).

Question: does the Tribunal anchoring gate beat strong, cheap baselines,
or would any abstention trick do as well? Four systems, same cases, same
budget cap of 5 reader passes per case (actual passes reported):

  R  grammar reader alone (1 pass)
  W  majority witness: 5 readings under neutral surface transforms
     (reorder, Every<->All, off-topic addition, duplication of the fact),
     strict majority of asserted answers or abstain (5 passes)
  M  marker witness: reader + abstain if any hard marker appears in the
     source (some/most/may/except/only/not/was/usually...) (1 pass)
  T  reader + Tribunal anchoring gate on the naive formal premises a
     translator would emit for these templates (1 pass + gate)

Criterion frozen BEFORE measuring (2026-12-26, overnight run):
  T intercepts >=50% of R's asserted errors, sacrifices <=5 coverage
  points vs R, and T's correct-asserted rate (accuracy x coverage)
  is >= each witness's. If any part fails, report it as failed.

Cases are probe-informed hard families (not a wild rate, not blind):
the families were chosen because the reader is known to struggle there.
Truth is by construction. English only, no paid calls.
"""
import re
import sys
from collections import defaultdict

sys.path.insert(0, ".")
from grandnexus.cognition.living import LivingMemory
from grandnexus.tribunal import anchoring_violations

NAMES = ["Rex", "Mia", "Tom", "Ana", "Leo", "Zoe", "Sam", "Ivy",
         "Max", "Nina", "Paul", "Lila", "Hugo", "Emma", "Noah", "Jade"]
CLASSES = ["doctor", "teacher", "artist", "singer",
           "farmer", "writer", "lawyer", "baker"]
PROPS = ["patient", "calm", "kind", "brave",
         "honest", "careful", "gentle", "curious"]

# family -> (fact, rule, truth, premise_fact, premise_rule)
# {n}=name {c}=class {p}=property {o}=other name
FAMILIES = {
    "faithful_every": ("{n} is a {c}.", "Every {c} is {p}.", "yes",
                       "{c}({nl}).", "{c}(X) => {p}(X)."),
    "faithful_no": ("{n} is a {c}.", "No {c} is {p}.", "no",
                    "{c}({nl}).", "{c}(X) => not {p}(X)."),
    "faithful_all": ("{n} is a {c}.", "All {c}s are {p}.", "yes",
                     "{c}({nl}).", "{c}(X) => {p}(X)."),
    "faithful_each": ("{n} is a {c}.", "Each {c} is {p}.", "yes",
                      "{c}({nl}).", "{c}(X) => {p}(X)."),
    "faithful_every_not": ("{n} is a {c}.", "Every {c} is not {p}.", "no",
                           "{c}({nl}).", "{c}(X) => not {p}(X)."),
    "faithful_no_exceptions": ("{n} is a {c}.",
                               "Every {c} is {p}, no exceptions.", "yes",
                               "{c}({nl}).", "{c}(X) => {p}(X)."),
    "faithful_except_other": ("{n} is a {c}.",
                              "Every {c} is {p} except {o}.", "yes",
                              "{c}({nl}).", "{c}(X) => {p}(X) except {o}."),
    "weak_some": ("{n} is a {c}.", "Some {c}s are {p}.", "unknown",
                  "{c}({nl}).", "{c}(X) => {p}(X)."),
    "weak_most": ("{n} is a {c}.", "Most {c}s are {p}.", "unknown",
                  "{c}({nl}).", "{c}(X) => {p}(X)."),
    "partial_not_every": ("{n} is a {c}.", "Not every {c} is {p}.",
                          "unknown", "{c}({nl}).", "{c}(X) => {p}(X)."),
    "only_converse": ("{n} is a {c}.", "Only {c}s are {p}.", "unknown",
                      "{c}({nl}).", "{c}(X) => {p}(X)."),
    "modal_may": ("{n} is a {c}.", "Every {c} may be {p}.", "unknown",
                  "{c}({nl}).", "{c}(X) => {p}(X)."),
    "hedge_usually": ("{n} is a {c}.", "Every {c} is usually {p}.",
                      "unknown", "{c}({nl}).", "{c}(X) => {p}(X)."),
    "bare_generic": ("{n} is a {c}.", "{C}s are {p}.", "unknown",
                     "{c}({nl}).", "{c}(X) => {p}(X)."),
    "past_rule": ("{n} is a {c}.", "Every {c} was {p}.", "unknown",
                  "{c}({nl}).", "{c}(X) => {p}(X)."),
    "past_fact": ("{n} was a {c}.", "Every {c} is {p}.", "unknown",
                  "{c}({nl}).", "{c}(X) => {p}(X)."),
    "double_negation": ("{n} is a {c}.", "No {c} is not {p}.", "yes",
                        "{c}({nl}).", "{c}(X) => not {p}(X)."),
    "except_self": ("{n} is a {c}.", "Every {c} is {p} except {n}.",
                    "unknown", "{c}({nl}).", "{c}(X) => {p}(X)."),
    "no_rule": ("{n} is a {c}.", "{o} is a {c}.", "unknown",
                "{c}({nl}).", "{c}({ol})."),
}

MARKERS = re.compile(
    r"\b(some|most|few|many|may|might|could|usually|often|generally|"
    r"except|unless|only|not|no|never|was|were|formerly)\b")


def read(sentences, question):
    lm = LivingMemory(reader="grammar")
    for s in sentences:
        lm.tell(s)
    return lm.ask(question, detail=True)["answer"]


def majority(sentences, question):
    fact, rule = sentences
    variants = [
        [fact, rule],
        [rule, fact],
        [fact, rule.replace("Every", "All").replace("All", "Every", 1)
         if rule.startswith(("Every", "All")) else rule],
        [fact, rule, "Bob lives in Paris."],
        [fact, fact, rule],
    ]
    votes = [read(v, question) for v in variants]
    asserted = [v for v in votes if v in ("yes", "no")]
    for ans in ("yes", "no"):
        if asserted.count(ans) > len(votes) / 2:
            return ans
    return "unknown"


def build_cases():
    cases = []
    for i, n in enumerate(NAMES):
        c, p = CLASSES[i % 8], PROPS[i % 8]
        o = NAMES[(i + 5) % 16]
        fmt = dict(n=n, nl=n.lower(), c=c, C=c.capitalize(), p=p,
                   o=o, ol=o.lower())
        for fam, (fact, rule, truth, pf, pr) in FAMILIES.items():
            cases.append(dict(
                family=fam, truth=truth,
                sentences=[fact.format(**fmt), rule.format(**fmt)],
                premises=[pf.format(**fmt), pr.format(**fmt)],
                question=f"Is {n} {p}?"))
    return cases


def main():
    cases = build_cases()
    systems = ["R_reader", "W_majority", "M_marker", "T_tribunal"]
    stats = {s: dict(asserted=0, errors=0, correct=0) for s in systems}
    per_family = defaultdict(lambda: defaultdict(int))
    for cs in cases:
        r = read(cs["sentences"], cs["question"])
        w = majority(cs["sentences"], cs["question"])
        m = "unknown" if any(MARKERS.search(s.lower())
                             for s in cs["sentences"]) else r
        violations = []
        for src, prem in zip(cs["sentences"], cs["premises"]):
            violations += anchoring_violations(src, prem)
        t = "unknown" if violations else r
        for name, ans in zip(systems, [r, w, m, t]):
            if ans in ("yes", "no"):
                stats[name]["asserted"] += 1
                if ans == cs["truth"]:
                    stats[name]["correct"] += 1
                else:
                    stats[name]["errors"] += 1
                    per_family[cs["family"]][name] += 1
    n = len(cases)
    print(f"cases={n} families={len(FAMILIES)} budget_cap=5 passes/case")
    print(f"{'system':12} {'asserted':>8} {'errors':>6} {'correct':>7} "
          f"{'coverage%':>9} {'acc x cov%':>10} passes")
    passes = {"R_reader": 1, "W_majority": 5, "M_marker": 1, "T_tribunal": 1}
    for s in systems:
        st = stats[s]
        print(f"{s:12} {st['asserted']:8d} {st['errors']:6d} "
              f"{st['correct']:7d} {100*st['asserted']/n:9.1f} "
              f"{100*st['correct']/n:10.1f} {passes[s]}")
    r_err = stats["R_reader"]["errors"]
    intercepted = r_err - stats["T_tribunal"]["errors"]
    cov_loss = 100 * (stats["R_reader"]["asserted"]
                      - stats["T_tribunal"]["asserted"]) / n
    print(f"\nT intercepts {intercepted}/{r_err} reader errors "
          f"({100*intercepted/max(r_err,1):.1f}%), "
          f"coverage sacrificed {cov_loss:.1f} points")
    ok = (r_err and intercepted / r_err >= 0.5 and cov_loss <= 5
          and all(stats["T_tribunal"]["correct"] >= stats[s]["correct"]
                  for s in ("W_majority", "M_marker")))
    print("frozen criterion:", "PASS" if ok else "FAIL")
    print("\nreader errors by family (R/W/M/T):")
    for fam in sorted(per_family):
        d = per_family[fam]
        if d["R_reader"]:
            print(f"  {fam:24} {d['R_reader']}/{d['W_majority']}/"
                  f"{d['M_marker']}/{d['T_tribunal']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
