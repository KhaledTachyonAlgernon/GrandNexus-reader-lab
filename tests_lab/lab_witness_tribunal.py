"""Witness parser inside the Tribunal (laboratory, offline, no paid API).

Pre-registered 2026-12-26 07:23 CET, criterion frozen BEFORE measuring.
Combined system C = witness-class parser as second reader; every premise
it extracts must pass the Tribunal anchoring gate (document level)
against its cited source sentence before the solver verdict is
certified; on any gate refusal C abstains, no silent fallback.

Compare at equal budget cap (5 reader passes/case, actual reported):
  R reader, T reader+gate, W witness alone, C witness+gate certification.
Sets (author-informed regressions, not blind rates):
  (a) 288 strong-witness cases, (b) 48 free-language canonical/free pairs.

Frozen criterion, C passes only if ALL hold:
  1. C asserted errors <= W errors on each set.
  2. C decidable-correct within 5 points of W on (a); C free-form
     asserted >= 80% of canonical asserted on (b).
  3. Undecidable abstention >= 95% on (a).
  4. Injected-premise arm: gate refuses >= 90% of mutated premises
     (polarity/quantifier/exception/direction, >= 24 mutations) while
     refusing <= 10% of faithful premises.
  5. Cost reported as passes/correct for every system.
Any failure is published as a negative result with per-family counts.
Generator, parser, gate and protocol share an author: existence /
upper-bound result only, not an honest wild rate.
"""
import re
import sys
from collections import defaultdict

sys.path.insert(0, ".")
sys.path.insert(0, "tests_lab")
from grandnexus.tribunal import anchoring_violations, anchoring_violations_document
from lab_strong_witness2 import build_cases, canon, read, tribunal, witness
from lab_reader_free_language import ROTATIONS, build_pairs
from grandnexus.cognition.reasoning.text_reasoner import TextReasoner


def extract_premises(sentences):
    """Formal premises the witness parser extracts, each with its citation.

    Mirrors the constructions witness() actually uses; sentences it
    ignores (weak quantifier, modal, past edition, false-that,
    injection) contribute no premise, but the document-level gate still
    sees them when checking the premises that are used.
    Returns list of (cited_index, premise_string).
    """
    out = []
    for i, raw in enumerate(sentences):
        s = raw.strip().rstrip(".").lower()
        m = re.match(r"if (\w+) is an? (\w+), then \w+ is (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(2))}({m.group(1)}) => "
                           f"{canon(m.group(3))}({m.group(1)})."))
            continue
        m = re.match(r"anyone who is an? (\w+) is (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(1))}(X) => {canon(m.group(2))}(X)."))
            continue
        m = re.match(r"not a single (\w+) is (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(1))}(X) => not {canon(m.group(2))}(X)."))
            continue
        m = re.match(r"(\w+)s are (never|invariably) (\w+)", s)
        if m:
            neg = "not " if m.group(2) == "never" else ""
            out.append((i, f"{canon(m.group(1))}(X) => {neg}{canon(m.group(3))}(X)."))
            continue
        m = re.match(r"only (\w+)s are (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(2))}(X) => {canon(m.group(1))}(X)."))
            continue
        m = re.match(r"every (\w+) is (\w+) or (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(1))}(X) => {canon(m.group(2))}(X) "
                           f"or {canon(m.group(3))}(X)."))
            continue
        m = re.match(r"every (\w+) is (?:an? )?(\w+)(?: except (\w+))?", s)
        if m:
            exc = f" except {m.group(3)}" if m.group(3) else ""
            out.append((i, f"{canon(m.group(1))}(X) => {canon(m.group(2))}(X){exc}."))
            continue
        m = re.match(r"no (\w+) is (\w+)", s)
        if m:
            out.append((i, f"{canon(m.group(1))}(X) => not {canon(m.group(2))}(X)."))
            continue
        for part in s.split(" and "):
            m = re.match(r"(\w+) is (not )?(?:an? )?(\w+)$", part)
            if m and m.group(1) not in ("every", "no", "only", "some", "most"):
                neg = "not " if m.group(2) else ""
                out.append((i, f"{neg}{canon(m.group(3))}({m.group(1)})."))
    return out


def combined(sentences, question):
    """C: witness verdict certified premise by premise, else abstain."""
    ans = witness(sentences, question)
    if ans not in ("yes", "no"):
        return "unknown"
    premises = extract_premises(sentences)
    if not premises:
        return "unknown"
    for idx, premise in premises:
        if anchoring_violations_document(sentences, idx, premise):
            return "unknown"
    return ans


def split_text(text):
    parts = [p.strip() for p in text.split(". ") if p.strip()]
    question = parts[-1]
    sentences = [p if p.endswith(".") else p + "." for p in parts[:-1]]
    return sentences, question


def score_system(answers_truths, passes_per_case=1):
    st = dict(asserted=0, errors=0, correct=0, decidable_correct=0,
              undecidable_abstain=0)
    decidable = sum(t in ("yes", "no") for _, t in answers_truths)
    undecidable = len(answers_truths) - decidable
    for ans, truth in answers_truths:
        if ans in ("yes", "no"):
            st["asserted"] += 1
            if ans == truth:
                st["correct"] += 1
                if truth in ("yes", "no"):
                    st["decidable_correct"] += 1
            else:
                st["errors"] += 1
        elif truth == "unknown":
            st["undecidable_abstain"] += 1
    st["n"] = len(answers_truths)
    st["decidable"] = decidable
    st["undecidable"] = undecidable
    st["passes_per_correct"] = (passes_per_case * st["n"] / st["correct"]
                                if st["correct"] else float("inf"))
    return st


def fmt(name, st):
    prec = 100 * st["correct"] / st["asserted"] if st["asserted"] else 0
    dc = (100 * st["decidable_correct"] / st["decidable"]
          if st["decidable"] else 0)
    ua = (100 * st["undecidable_abstain"] / st["undecidable"]
          if st["undecidable"] else 0)
    return (f"{name:4} assert={st['asserted']:3d} err={st['errors']:3d} "
            f"prec={prec:5.1f}% decidable-correct={dc:5.1f}% "
            f"undecidable-abstain={ua:5.1f}% "
            f"passes/correct={st['passes_per_correct']:.2f}")


def injected_arm(cases):
    """Mutate faithful rule premises vs their cited source (sentence gate)."""
    faithful = {}   # (source, premise) -> True, rule premises only
    for cs in cases:
        for idx, premise in extract_premises(cs["sentences"]):
            if "=>" in premise and "(X)" in premise:
                faithful[(cs["sentences"][idx], premise)] = True
    pairs = sorted(faithful)
    faithful_refused = sum(
        bool(anchoring_violations(src, prem)) for src, prem in pairs)
    mutations = []  # (kind, source, mutated_premise)
    for src, prem in pairs:
        m = re.match(r"(\w+)\(X\) => (not )?(\w+)\(X\)( except \w+)?\.$", prem)
        if not m:
            continue
        ant, neg, cons, exc = m.group(1), m.group(2) or "", m.group(3), m.group(4) or ""
        # polarity flip
        flip = "" if neg else "not "
        mutations.append(("polarity", src,
                          f"{ant}(X) => {flip}{cons}(X){exc}."))
        # direction swap
        mutations.append(("direction", src,
                          f"{cons}(X) => {neg}{ant}(X){exc}."))
        # exception: drop a real one, or invent one
        if exc:
            mutations.append(("exception", src,
                              f"{ant}(X) => {neg}{cons}(X)."))
        else:
            mutations.append(("exception", src,
                              f"{ant}(X) => {neg}{cons}(X) except zed."))
        # quantifier: universal premise cited to a weakened source
        mutations.append(("quantifier", f"Some {ant}s are {cons}.", prem))
    by_kind = defaultdict(lambda: [0, 0])  # kind -> [refused, total]
    for kind, src, prem in mutations:
        by_kind[kind][1] += 1
        if anchoring_violations(src, prem):
            by_kind[kind][0] += 1
    refused = sum(v[0] for v in by_kind.values())
    return pairs, faithful_refused, mutations, refused, by_kind


def main():
    # ---- set (a): 288 strong-witness cases ----
    cases = build_cases()
    answers = {s: [] for s in "RTWC"}
    fam_errors = defaultdict(lambda: defaultdict(int))
    fam_abstain_c = defaultdict(int)
    for cs in cases:
        r = read(cs["sentences"], cs["question"])
        ans = {
            "R": r,
            "T": tribunal(cs["sentences"], cs["question"], cs["vocab"], r),
            "W": witness(cs["sentences"], cs["question"]),
            "C": combined(cs["sentences"], cs["question"]),
        }
        for s, a in ans.items():
            answers[s].append((a, cs["truth"]))
            if a in ("yes", "no") and a != cs["truth"]:
                fam_errors[cs["family"]][s] += 1
        if ans["C"] == "unknown" and ans["W"] in ("yes", "no"):
            fam_abstain_c[cs["family"]] += 1
    stats_a = {s: score_system(v) for s, v in answers.items()}
    print(f"SET A: {len(cases)} cases, decidable={stats_a['R']['decidable']}, "
          f"undecidable={stats_a['R']['undecidable']}, budget cap 5 passes/case, "
          f"actual 1 pass/case each")
    for s in "RTWC":
        print("  " + fmt(s, stats_a[s]))

    # ---- set (b): 48 free-language pairs ----
    reader = TextReasoner(mode="grammar")
    pairs = build_pairs()
    stats_b = {}
    fam_b = defaultdict(lambda: defaultdict(int))
    for form in ("canonical", "free"):
        ans = {s: [] for s in "RTWC"}
        for pair in pairs:
            text = pair[form]
            sentences, question = split_text(text)
            r = reader.answer(text, write_back=False)["answer"]
            name = text.split()[0].strip(",")
            vocab = [v for n, cls, prop in ROTATIONS if n == name
                     for v in (cls, prop)]
            a = {
                "R": r,
                "T": tribunal(sentences, question, vocab, r),
                "W": witness(sentences, question),
                "C": combined(sentences, question),
            }
            for s, v in a.items():
                ans[s].append((v, pair["truth"]))
                if v in ("yes", "no"):
                    fam_b[pair["family"]][f"{form}_{s}"] += 1
        stats_b[form] = {s: score_system(v) for s, v in ans.items()}
        print(f"SET B {form}: {len(pairs)} texts")
        for s in "RTWC":
            print("  " + fmt(s, stats_b[form][s]))
    print("  asserted by family (canonical/free, R/T/W/C):")
    for fam in sorted(fam_b):
        d = fam_b[fam]
        print(f"    {fam:26} " + "/".join(
            f"{d[f'canonical_{s}']}/{d[f'free_{s}']}" for s in "RTWC"))

    # ---- injected-premise arm ----
    pairs_f, faithful_refused, mutations, refused, by_kind = injected_arm(cases)
    print(f"INJECTED ARM: {len(pairs_f)} unique faithful rule premises, "
          f"gate refused {faithful_refused} "
          f"({100*faithful_refused/max(len(pairs_f),1):.1f}%)")
    for kind in sorted(by_kind):
        r_, t_ = by_kind[kind]
        print(f"  {kind:10} refused {r_}/{t_} ({100*r_/t_:.1f}%)")
    print(f"  total mutations {len(mutations)}, refused {refused} "
          f"({100*refused/max(len(mutations),1):.1f}%)")

    # ---- frozen criterion, as worded ----
    dc = lambda st: 100 * st["decidable_correct"] / st["decidable"]
    ua_c = 100 * stats_a["C"]["undecidable_abstain"] / stats_a["C"]["undecidable"]
    c1 = (stats_a["C"]["errors"] <= stats_a["W"]["errors"]
          and stats_b["canonical"]["C"]["errors"] <= stats_b["canonical"]["W"]["errors"]
          and stats_b["free"]["C"]["errors"] <= stats_b["free"]["W"]["errors"])
    c2a = dc(stats_a["C"]) >= dc(stats_a["W"]) - 5
    c2b = (stats_b["free"]["C"]["asserted"]
           >= 0.8 * stats_b["canonical"]["C"]["asserted"])
    c3 = ua_c >= 95
    c4 = (len(mutations) >= 24
          and refused / len(mutations) >= 0.90
          and faithful_refused / max(len(pairs_f), 1) <= 0.10)
    print("\nFROZEN CRITERION:")
    print(f"  1 errors C<=W each set: {c1} "
          f"(A {stats_a['C']['errors']}vs{stats_a['W']['errors']}, "
          f"B-can {stats_b['canonical']['C']['errors']}vs"
          f"{stats_b['canonical']['W']['errors']}, "
          f"B-free {stats_b['free']['C']['errors']}vs"
          f"{stats_b['free']['W']['errors']})")
    print(f"  2a decidable-correct C within 5pts of W on A: {c2a} "
          f"({dc(stats_a['C']):.1f}% vs {dc(stats_a['W']):.1f}%)")
    print(f"  2b C free asserted >=80% canonical on B: {c2b} "
          f"({stats_b['free']['C']['asserted']} vs "
          f"{stats_b['canonical']['C']['asserted']})")
    print(f"  3 undecidable abstention >=95% on A: {c3} ({ua_c:.1f}%)")
    print(f"  4 gate not decorative: {c4} "
          f"(mutated refused {100*refused/len(mutations):.1f}%, "
          f"faithful refused {100*faithful_refused/len(pairs_f):.1f}%)")
    print("  5 cost passes/correct reported above for R/T/W/C: True")
    passed = c1 and c2a and c2b and c3 and c4
    print("VERDICT:", "PASS" if passed else "FAIL")
    if fam_errors:
        print("errors by family (R/T/W/C):")
        for fam in sorted(fam_errors):
            d = fam_errors[fam]
            print(f"  {fam:26} " + "/".join(str(d[s]) for s in "RTWC"))
    if fam_abstain_c:
        print("C abstained where W asserted, by family:")
        for fam in sorted(fam_abstain_c):
            print(f"  {fam:26} {fam_abstain_c[fam]}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
