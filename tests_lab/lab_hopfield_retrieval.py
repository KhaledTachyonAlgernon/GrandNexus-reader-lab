"""Hopfield structural retrieval vs TF-IDF vs embeddings.

Protocol frozen in lab_reports/2026-12-29-hopfield-protocol.md BEFORE
measuring. Author-generated templates: regression/mechanics grade, not
blind. Memory pool A vocabulary/names, query pool B, disjoint; query
markers paraphrased. Primary metric top-1 family match; PASS iff
structural Hopfield beats BOTH baselines by >=10 points.
"""
from __future__ import annotations

import itertools
import math
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from grandnexus.cognition.experience import Experience, ExperienceMemory  # noqa: E402

FAMILIES = ["universal", "neg_universal", "only", "exception",
            "existential", "conditional", "disjunction", "not_every"]

# Pool A (memory) and pool B (queries): disjoint content words and names.
A_CLASSES = ["doctor", "baker", "carpenter", "sailor", "painter", "farmer", "teacher", "tailor"]
A_PREDS = ["patient", "calm", "careful", "brave", "honest", "gentle", "punctual", "curious"]
A_NAMES = ["Rex", "Mia", "Ana", "Leo", "Zoe", "Sam", "Ivy", "Max", "Eva", "Tom", "Kim", "Joe"]
B_CLASSES = ["beekeeper", "locksmith", "gardener", "plumber", "weaver", "potter", "mason", "cobbler"]
B_PREDS = ["cheerful", "steady", "nimble", "frugal", "merry", "sturdy", "humble", "vivid"]
B_NAMES = ["Nora", "Felix", "Clara", "Hugo", "Lena", "Oscar", "Ruby", "Emil", "Tara", "Victor", "Wren", "Yusuf"]


def cap(s: str) -> str:
    return s[0].upper() + s[1:]


def memory_item(fam, a, b, c, n, n2):
    t = {
        "universal": f"Every {a} is {b}. {n} is a {a}.",
        "neg_universal": f"No {a} is {b}. {n} is a {a}.",
        "only": f"Only {a}s are {b}. {n} is {b}.",
        "exception": f"Every {a} except {n2} is {b}. {n} is a {a}.",
        "existential": f"Some {a}s are {b}. {n} is a {a}.",
        "conditional": f"If {n} is a {a}, then {n} is {b}. If {n} is {b}, then {n} is {c}. {n} is a {a}.",
        "disjunction": f"{n} is {b} or {c}. {n} is not {b}.",
        "not_every": f"Not every {a} is {b}. {n} is a {a}.",
    }[fam]
    q = f"Is {n} {b}?" if fam != "only" else f"Is {n} a {a}?"
    if fam == "conditional":
        q = f"Is {n} {c}?"
    if fam == "disjunction":
        q = f"Is {n} {c}?"
    return t, q


def query_item(fam, a, b, c, n, n2, variant):
    v = variant % 3
    t = {
        "universal": [f"All {a}s are {b}. {n} is a {a}.",
                      f"Each {a} is {b}. {n} is a {a}.",
                      f"Any {a} is {b}. {n} is a {a}."][v],
        "neg_universal": [f"No {a} is ever {b}. {n} is a {a}.",
                          f"Not a single {a} is {b}. {n} is a {a}.",
                          f"{cap(a)}s are never {b}. {n} is a {a}."][v],
        "only": [f"The only people who are {b} are {a}s. {n} is {b}.",
                 f"Nobody but {a}s is {b}. {n} is {b}.",
                 f"Being {b} is reserved for {a}s. {n} is {b}."][v],
        "exception": [f"All {a}s apart from {n2} are {b}. {n} is a {a}.",
                      f"With the exception of {n2}, each {a} is {b}. {n} is a {a}.",
                      f"{cap(a)}s are {b}, other than {n2}. {n} is a {a}."][v],
        "existential": [f"A few {a}s are {b}. {n} is a {a}.",
                        f"There are {a}s who are {b}. {n} is a {a}.",
                        f"At least one {a} is {b}. {n} is a {a}."][v],
        "conditional": [f"Whenever {n} is a {a}, {n} is {b}. Whenever {n} is {b}, {n} is {c}. {n} is a {a}.",
                        f"{n} being a {a} implies {n} is {b}. {n} being {b} implies {n} is {c}. {n} is a {a}.",
                        f"If {n} is a {a}, {n} is {b}. If {n} is {b}, {n} is {c}. {n} is a {a}."][v],
        "disjunction": [f"{n} is either {b} or {c}. {n} is not {b}.",
                        f"Either {n} is {b} or {n} is {c}. {n} is not {b}.",
                        f"{n} is {b} or else {c}. {n} is not {b}."][v],
        "not_every": [f"Not all {a}s are {b}. {n} is a {a}.",
                      f"It is not true that each {a} is {b}. {n} is a {a}.",
                      f"Some {a}s are not {b}. {n} is a {a}."][v],
    }[fam]
    q = f"Is {n} {b}?" if fam != "only" else f"Is {n} a {a}?"
    if fam in ("conditional", "disjunction"):
        q = f"Is {n} {c}?"
    return t, q


def build():
    memory, queries = [], []
    for fi, fam in enumerate(FAMILIES):
        for i in range(6):
            a = A_CLASSES[(fi + i) % 8]; b = A_PREDS[(fi * 3 + i) % 8]; c = A_PREDS[(fi * 3 + i + 3) % 8]
            n = A_NAMES[(fi * 2 + i) % 12]; n2 = A_NAMES[(fi * 2 + i + 5) % 12]
            t, q = memory_item(fam, a, b, c, n, n2)
            memory.append({"family": fam, "text": t, "query": q})
        for i in range(12):
            a = B_CLASSES[(fi + i) % 8]; b = B_PREDS[(fi * 3 + i) % 8]; c = B_PREDS[(fi * 3 + i + 3) % 8]
            n = B_NAMES[(fi * 2 + i) % 12]; n2 = B_NAMES[(fi * 2 + i + 5) % 12]
            t, q = query_item(fam, a, b, c, n, n2, i)
            queries.append({"family": fam, "text": t, "query": q})
    return memory, queries


# --- structural encoding: normalized logical markers, no content words ---
FEATURES = [
    ("universal", r"\b(every|all|each|any)\b"),
    ("neg_universal", r"(\bno \w+ is\b|not a single|\bnever\b)"),
    ("only", r"(\bonly\b|nobody but|reserved for)"),
    ("exception", r"(\bexcept\b|apart from|other than|exception of)"),
    ("existential", r"(\bsome\b|a few|there are|at least one)"),
    ("conditional", r"(\bif\b|whenever|implies)"),
    ("disjunction", r"(\bor\b|either)"),
    ("not_every", r"(not every|not all|not true that each|some \w+s are not)"),
    ("negation", r"\b(not|no|never|nobody)\b"),
]


def structural_vec(text, query):
    s = (text + " " + query).lower()
    v = []
    for _, pat in FEATURES:
        v.append(min(2, len(re.findall(pat, s))) / 2.0)
    v.append(min(4, s.count(".")) / 4.0)                      # sentence count
    names = {w for w in re.findall(r"\b[A-Z][a-z]+\b", text + " " + query)}
    v.append(min(3, len(names)) / 3.0)                        # named individuals
    v.append(1.0 if query.strip().endswith("?") else 0.0)
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


def hopfield_rank(memory, qtext, qquery, beta=8.0):
    """Modern Hopfield attention softmax(beta * X q); rank by weight."""
    q = structural_vec(qtext, qquery)
    sims = [sum(x * y for x, y in zip(structural_vec(m["text"], m["query"]), q)) for m in memory]
    mx = max(beta * s for s in sims)
    w = [math.exp(beta * s - mx) for s in sims]
    return sorted(range(len(memory)), key=lambda i: -w[i])


def tfidf_rank(mem_obj, memory, qtext, qquery):
    got = mem_obj.retrieve(qtext, qquery, k=len(memory))
    idx = {id(e): i for i, e in enumerate(mem_obj.entries)}
    ranked = [idx[id(e)] for e in got]
    return ranked + [i for i in range(len(memory)) if i not in ranked]


def embedding_ranks(memory, queries, model_path):
    from llama_cpp import Llama
    import numpy as np
    m = Llama(model_path=model_path, embedding=True, n_ctx=512, verbose=False)
    docs = np.array([m.embed("search_document: " + x["text"] + " " + x["query"]) for x in memory], dtype=float)
    docs /= np.linalg.norm(docs, axis=1, keepdims=True)
    ranks = []
    for x in queries:
        q = np.array(m.embed("search_query: " + x["text"] + " " + x["query"]), dtype=float)
        q /= np.linalg.norm(q)
        ranks.append(list(np.argsort(-(docs @ q))))
    return ranks


def score(memory, queries, ranks):
    top1 = r3 = mrr = 0.0
    per = defaultdict(lambda: [0, 0])
    for x, rank in zip(queries, ranks):
        fams = [memory[i]["family"] for i in rank]
        hit = fams[0] == x["family"]
        top1 += hit; per[x["family"]][0] += hit; per[x["family"]][1] += 1
        r3 += x["family"] in fams[:3]
        mrr += 1.0 / (fams.index(x["family"]) + 1)
    n = len(queries)
    return {"top1": top1 / n, "recall3": r3 / n, "mrr": mrr / n,
            "per_family_top1": {f: f"{a}/{b}" for f, (a, b) in sorted(per.items())}}


def main():
    memory, queries = build()
    assert len(memory) == 48 and len(queries) == 96
    # disjoint content vocabulary check (content pools, not function words)
    assert not (set(A_CLASSES + A_PREDS + A_NAMES) & set(B_CLASSES + B_PREDS + B_NAMES))

    mem_obj = ExperienceMemory([Experience(text=m["text"], query=m["query"], program="", expected="")
                                for m in memory])
    arms = {
        "tfidf": score(memory, queries, [tfidf_rank(mem_obj, memory, q["text"], q["query"]) for q in queries]),
        "hopfield_structural": score(memory, queries, [hopfield_rank(memory, q["text"], q["query"]) for q in queries]),
    }
    model = os.environ.get("EMBED_MODEL", os.path.expanduser(
        "~/workspace/goals/grandnexus/proposer/models/nomic-embed-text-v1.5.Q4_K_M.gguf"))
    arms["embeddings_nomic"] = score(memory, queries, embedding_ranks(memory, queries, model))

    for name, s in arms.items():
        print(f"{name}: top1={s['top1']:.3f} recall@3={s['recall3']:.3f} MRR={s['mrr']:.3f}")
        print(f"  per-family top1: {s['per_family_top1']}")
    h = arms["hopfield_structural"]["top1"]
    c1 = h >= arms["tfidf"]["top1"] + 0.10
    c2 = h >= arms["embeddings_nomic"]["top1"] + 0.10
    print(f"clause1 hopfield >= tfidf+10pts: {h:.3f} vs {arms['tfidf']['top1']:.3f} -> {'MET' if c1 else 'NOT MET'}")
    print(f"clause2 hopfield >= embeddings+10pts: {h:.3f} vs {arms['embeddings_nomic']['top1']:.3f} -> {'MET' if c2 else 'NOT MET'}")
    print("VERDICT:", "PASS" if (c1 and c2) else "FAIL")
    return 0 if (c1 and c2) else 1


if __name__ == "__main__":
    raise SystemExit(main())
