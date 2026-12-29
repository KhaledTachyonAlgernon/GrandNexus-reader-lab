#!/usr/bin/env python3
"""Sealed D back-translation: S (guide + <=4 retrieved back-translated
examples) vs A (exact one-pass), paired, Qwen3-4B, frozen gate.
Protocol: lab_reports/2026-12-29-backtranslation-protocol.md.
Aggregate only; items never printed.
Usage: run_backtranslation.py <corpus_sha256> <pairs_sha256>"""
import hashlib, importlib.util, json, os, re, sys, time
from collections import Counter
sys.path.insert(0, "/home/hatch/workspace/goals/grandnexus/GrandNexus-reader-lab")
_spec = importlib.util.spec_from_file_location(
    "holdout_v2_core",
    "/home/hatch/workspace/goals/grandnexus/hidden_files/holdout_v2_core_2026-12-26-1823.py")
_core = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_core)

HERE = "/home/hatch/workspace/goals/grandnexus/hidden_files"
CORPUS = f"{HERE}/backtranslation-corpus-sealed.json"
PAIRS = f"{HERE}/backtranslation-training-pairs.json"
RESULTS = f"{HERE}/backtranslation-results.json"
CHECKPOINT = f"{HERE}/backtranslation-checkpoint.json"
MODEL = "/home/hatch/workspace/goals/grandnexus/proposer/models/Qwen3-4B-Q4_K_M.gguf"

# --- Arm A: one-pass contract identical to holdout v2 / twopass ---
GRAMMAR_A = r'''
root ::= undecidable | full
undecidable ::= "{" ws "\"undecidable\"" ws ":" ws "true" ws "}"
full ::= "{" ws "\"premises\"" ws ":" ws "[" ws premises ws "]" ws "," ws "\"query\"" ws ":" ws query ws "}"
premises ::= (premise ("," ws premise)*)?
premise ::= "{" ws "\"cited\"" ws ":" ws digit ws "," ws "\"premise\"" ws ":" ws "\"" form "\"" ws "}"
form ::= fact | rule
fact ::= ("not ")? ident "(" ident ")."
rule ::= ident "(X) => " ("not ")? ident "(X)."
query ::= "{" ws "\"individual\"" ws ":" ws "\"" ident "\"" ws "," ws "\"predicate\"" ws ":" ws "\"" ident "\"" ws "}"
ident ::= [a-z] [a-z0-9_]*
digit ::= [0-9]
ws ::= [ \t\n]*
'''
SYSTEM_A = """You formalise a short English text into logic premises. Output JSON only.

Premise forms (the only ones allowed, unary predicates):
- fact: "doctor(rex)." or negated "not surgeon(ben)."
- rule: "doctor(X) => patient(X)." or "nurse(X) => not careless(X)."
Use predicate words taken from the text itself, lowercased, singular
(doctor, patient, nurse), never placeholder letters. Individual names
lowercased. Cite each premise with the index of its source sentence.
Also formalise the question as {"individual": ..., "predicate": ...}.

Formalise faithfully. If a sentence cannot be expressed in these forms
without dropping a qualifier (exception, only, modal, relation between
two individuals, time), omit that premise rather than dropping the
qualifier. If the question has no single individual and predicate,
output {"undecidable": true}. /no_think"""
FEWSHOT_USER = "Sentences:\n0: Rex is a doctor.\n1: Every doctor is patient.\nQuestion: Is Rex patient?"
FEWSHOT_ASSISTANT = ('{"premises": [{"cited": 0, "premise": "doctor(rex)."}, '
                     '{"cited": 1, "premise": "doctor(X) => patient(X)."}], '
                     '"query": {"individual": "rex", "predicate": "patient"}}')

# --- Frozen guide (verbatim in protocol) ---
GUIDE = """GUIDE (distilled from back-translated training pairs):
- Always formalise every expressible sentence; never output undecidable just because the answer is unknown. Omit only the inexpressible sentence; the solver returns unknown.
- Reuse one exact surface word (lowercase singular) per meaning in fact, rule and query; never switch to a synonym.
- Fact+rule: include both with the same predicate spelling so they chain. Cite each sentence index.
- Negation: "not p(a)." / "p(X) => not q(X)." — keep polarity.
- Exception/unless/not every/some/most/may/former/or: omit that whole sentence, keep the rest; never drop the qualifier and keep the rule.
- Only p are q means q(X) => p(X), never p(X) => q(X).
- A fact about one person never transfers to another.
Examples (text -> exact output):"""

FAMILY_MARKERS = {
    "exception": r"\b(except|unless|apart from|other than|exempt\w*)\b",
    "only": r"\bonly\b",
    "not_every": r"\b(not every|not all|some|most|few|usually|often)\b",
    "negated": r"\b(not|no|never|none)\b|n't\b",
    "disjunction": r"\b(or|either)\b",
    "chain": r"\b(every|all|anyone|whoever|each|invariably)\b",
}
OMIT_EXTRA = r"\b(may|might|could|must|former\w*|used to|no longer|if|whenever|provided)\b"
DEFAULT_FAMILIES = ["chain", "negated", "only", "exception"]
# specific markers outrank generic chain/negation on ties
FAMILY_PRIORITY = {fam: i for i, fam in enumerate(
    ["exception", "only", "not_every", "disjunction", "negated", "chain"])}

def split_sentences(source):
    return [p.strip() for p in
            re.split(r"(?<=[.?!])\s+", source.strip()) if p.strip()]

def retrieve(pairs, sentences, question):
    """Structural-marker retrieval, deterministic, <=4, one per family
    in first pass. No eval labels used."""
    text = " ".join(sentences) + " " + question
    scores = {fam: (2 if re.search(pat, text, re.I) else 0)
              for fam, pat in FAMILY_MARKERS.items()}
    if re.search(OMIT_EXTRA, text, re.I):
        for fam in ("exception", "not_every", "disjunction"):
            scores[fam] += 1
    if all(v == 0 for v in scores.values()):
        chosen = []
        for fam in DEFAULT_FAMILIES:
            cand = sorted([p for p in pairs if p["family"] == fam],
                          key=lambda p: p["id"])
            if cand:
                chosen.append(cand[0])
        return chosen[:4]
    ranked = sorted(pairs, key=lambda p: (-scores[p["family"]],
                                          FAMILY_PRIORITY[p["family"]],
                                          p["id"]))
    chosen, seen_fam = [], set()
    for p in ranked:
        if p["family"] in seen_fam:
            continue
        chosen.append(p); seen_fam.add(p["family"])
        if len(chosen) == 4:
            break
    return chosen

def render_example(pair):
    body = " ".join(f"{i}: {s}" for i, s in
                    enumerate(split_sentences(pair["source"])))
    out = json.dumps(pair["program"], separators=(",", ":"))
    return f"Text: {body} Question: {pair['question']}\nOutput: {out}"

def prompt(sentences, question, system):
    body = "\n".join(f"{i}: {s}" for i, s in enumerate(sentences))
    return (f"<|im_start|>system\n{system}<|im_end|>\n"
            f"<|im_start|>user\n{FEWSHOT_USER}<|im_end|>\n"
            f"<|im_start|>assistant\n{FEWSHOT_ASSISTANT}<|im_end|>\n"
            f"<|im_start|>user\nSentences:\n{body}\nQuestion: {question}"
            f"<|im_end|>\n<|im_start|>assistant\n")

def gen(llm, text, grammar):
    t0 = time.time()
    out = llm(text, max_tokens=256, temperature=0.0, grammar=grammar)
    wall = time.time() - t0
    usage = out["usage"]
    try:
        data = json.loads(out["choices"][0]["text"])
    except Exception:
        data = {"_unparsed": True}
    return data, usage["prompt_tokens"], usage["completion_tokens"], wall

def dry():
    pairs = [{"id": f"train-{fam}-1", "family": fam,
              "source": "Mirela is a beekeeper. Every beekeeper is punctual.",
              "question": "Is Mirela punctual?",
              "program": {"premises": [{"cited": 0,
                                        "premise": "beekeeper(mirela)."}],
                          "query": {"individual": "mirela",
                                    "predicate": "punctual"}}}
             for fam in FAMILY_MARKERS]
    cases = [
        (["Every nurse is calm, except Ana.", "Ana is a nurse."],
         "Is Ana calm?", "exception"),
        (["Only nurses are calm.", "Ana is calm."], "Is Ana a nurse?",
         "only"),
        (["Ana is a nurse."], "Is Ana calm?", "chain"),  # default first
    ]
    for sentences, q, want_first in cases:
        got = retrieve(pairs, sentences, q)
        assert len(got) == 4 and len({p["family"] for p in got}) == 4, got
        assert got[0]["family"] == want_first, (got, want_first)
        print("dry", want_first, [p["family"] for p in got])
    print("guide sha256", hashlib.sha256(GUIDE.encode()).hexdigest())
    print("example chars", len(render_example(pairs[0])))
    print("dry OK (mechanics only)")

def main():
    if "--dry" in sys.argv:
        dry(); return 0
    if len(sys.argv) != 3:
        sys.exit("usage: run_backtranslation.py <corpus_sha> <pairs_sha>")
    expected_corpus, expected_pairs = sys.argv[1], sys.argv[2]
    if os.path.exists(RESULTS):
        sys.exit("refusing: results exist (one-shot)")
    blob = open(CORPUS, "rb").read()
    sha = hashlib.sha256(blob).hexdigest()
    if sha != expected_corpus:
        sys.exit("refusing: corpus fingerprint mismatch")
    pairs_blob = open(PAIRS, "rb").read()
    pairs_sha = hashlib.sha256(pairs_blob).hexdigest()
    if pairs_sha != expected_pairs:
        sys.exit("refusing: pairs fingerprint mismatch")
    pairs = json.loads(pairs_blob)["pairs"]
    items = json.loads(blob)
    assert len(items) == 60
    rows, wall_a, wall_s = [], 0.0, 0.0
    if os.path.exists(CHECKPOINT):
        ck = json.load(open(CHECKPOINT))
        if ck.get("fingerprint") != sha or ck.get("pairs_sha") != pairs_sha:
            sys.exit("refusing: checkpoint fingerprint differs")
        rows, wall_a, wall_s = ck["rows"], ck["wall_a"], ck["wall_s"]
        print("resuming", len(rows), flush=True)
    done = {r["id"] for r in rows}
    from grandnexus.tribunal.anchoring import anchoring_violations_document
    from llama_cpp import Llama, LlamaGrammar
    llm = Llama(model_path=MODEL, n_ctx=2048, n_threads=4, seed=0,
                verbose=False)
    grammar = LlamaGrammar.from_string(GRAMMAR_A)
    for it in items:
        if it["id"] in done:
            continue
        sentences = split_sentences(it["source"])
        try:
            data_a, pa, ca, wa = gen(
                llm, prompt(sentences, it["question"], SYSTEM_A), grammar)
            arms_a, _ = _core.run_item(sentences, data_a,
                                       anchoring_violations_document)
            examples = retrieve(pairs, sentences, it["question"])
            system_s = (SYSTEM_A + "\n\n" + GUIDE + "\n"
                        + "\n".join(render_example(p) for p in examples))
            data_s, ps, cs, ws = gen(
                llm, prompt(sentences, it["question"], system_s), grammar)
            arms_s, _ = _core.run_item(sentences, data_s,
                                       anchoring_violations_document)
            wall_a += wa; wall_s += ws
            row = {"id": it["id"], "kind": it["class"], "label": it["truth"],
                   "A": arms_a["B"][0], "A_cause": arms_a["B"][1],
                   "A_unc": arms_a["A"][0],
                   "S": arms_s["B"][0], "S_cause": arms_s["B"][1],
                   "S_unc": arms_s["A"][0],
                   "retrieved": [p["family"] for p in examples],
                   "ptok_a": pa, "ctok_a": ca, "ptok_s": ps, "ctok_s": cs}
        except Exception as e:
            cause = f"harness_error:{type(e).__name__}"
            row = {"id": it["id"], "kind": it["class"], "label": it["truth"],
                   "A": "unknown", "A_cause": cause, "A_unc": "unknown",
                   "S": "unknown", "S_cause": cause, "S_unc": "unknown",
                   "retrieved": [], "ptok_a": 0, "ctok_a": 0,
                   "ptok_s": 0, "ctok_s": 0}
        rows.append(row)
        tmp = CHECKPOINT + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"fingerprint": sha, "pairs_sha": pairs_sha,
                       "rows": rows, "wall_a": wall_a, "wall_s": wall_s}, f)
        os.replace(tmp, CHECKPOINT)
        if len(rows) % 10 == 0:
            print("done", len(rows), flush=True)
    dec = [r for r in rows if r["label"] in ("yes", "no")]
    und = [r for r in rows if r["label"] == "unknown"]
    def stats(arm):
        return {"asserted": sum(r[arm] in ("yes", "no") for r in rows),
                "errors": sum(r[arm] in ("yes", "no")
                              and r[arm] != r["label"] for r in rows),
                "decidable_correct": sum(r[arm] == r["label"] for r in dec),
                "decidable_n": len(dec),
                "undecidable_abstained": sum(r[arm] == "unknown"
                                             for r in und),
                "undecidable_n": len(und),
                "causes": dict(Counter(
                    r[arm + "_cause"].split(":")[0] for r in rows))}
    sa, ss = stats("A"), stats("S")
    pa_rate = sa["decidable_correct"] / len(dec)
    ps_rate = ss["decidable_correct"] / len(dec)
    c1 = ps_rate >= pa_rate + 0.10
    c2 = ss["errors"] <= sa["errors"]
    c3 = (ss["undecidable_abstained"] / len(und) >= 0.95) if und else False
    verdict = "PASS" if (c1 and c2 and c3) else "FAIL"
    out = {"corpus_sha256": sha, "pairs_sha256": pairs_sha,
           "guide_sha256": hashlib.sha256(GUIDE.encode()).hexdigest(),
           "n": len(rows), "A_onepass_gate": sa, "S_backtranslation_gate": ss,
           "A_decidable_rate": pa_rate, "S_decidable_rate": ps_rate,
           "underpowered_A_lt_30": pa_rate < 0.30,
           "clauses": {"S_ge_A_plus_10pts": c1, "S_errors_le_A": c2,
                       "S_undecidable_abstention_ge_95": c3},
           "tokens": {"A_prompt": sum(r["ptok_a"] for r in rows),
                      "A_completion": sum(r["ctok_a"] for r in rows),
                      "S_prompt": sum(r["ptok_s"] for r in rows),
                      "S_completion": sum(r["ctok_s"] for r in rows)},
           "wall_seconds": {"A": round(wall_a, 1), "S": round(wall_s, 1)},
           "retrieval_family_counts": dict(Counter(
               fam for r in rows for fam in r["retrieved"])),
           "verdict": verdict}
    with open(RESULTS, "x") as f:
        json.dump(out, f, indent=1)
    if os.path.exists(CHECKPOINT):
        os.remove(CHECKPOINT)
    print(json.dumps(out, indent=1))
    print("VERDICT:", verdict)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
