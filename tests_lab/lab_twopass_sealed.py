#!/usr/bin/env python3
"""Sealed two-pass closed-vocabulary vs one-pass, paired, Qwen3-4B,
frozen gate. Aggregate only; items never printed.
Usage: run_twopass.py <sha256>"""
import hashlib, importlib.util, json, os, re, sys, time
from collections import Counter
sys.path.insert(0, "/home/hatch/workspace/goals/grandnexus/GrandNexus-reader-lab")
_spec = importlib.util.spec_from_file_location(
    "holdout_v2_core",
    "/home/hatch/workspace/goals/grandnexus/hidden_files/holdout_v2_core_2026-12-26-1823.py")
_core = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_core)
from grandnexus.tribunal.anchoring import anchoring_violations_document
from llama_cpp import Llama, LlamaGrammar

HERE = "/home/hatch/workspace/goals/grandnexus/hidden_files"
CORPUS = f"{HERE}/twopass-corpus-sealed.json"
RESULTS = f"{HERE}/twopass-results.json"
CHECKPOINT = f"{HERE}/twopass-checkpoint.json"
MODEL = "/home/hatch/workspace/goals/grandnexus/proposer/models/Qwen3-4B-Q4_K_M.gguf"
if len(sys.argv) != 2:
    sys.exit("usage: run_twopass.py <expected_sha256>")
EXPECTED = sys.argv[1]

# --- Arm A: one-pass contract identical to holdout v2 ---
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

def prompt_a(sentences, question):
    body = "\n".join(f"{i}: {s}" for i, s in enumerate(sentences))
    return (f"<|im_start|>system\n{SYSTEM_A}<|im_end|>\n"
            f"<|im_start|>user\n{FEWSHOT_USER}<|im_end|>\n"
            f"<|im_start|>assistant\n{FEWSHOT_ASSISTANT}<|im_end|>\n"
            f"<|im_start|>user\nSentences:\n{body}\nQuestion: {question}"
            f"<|im_end|>\n<|im_start|>assistant\n")

# --- Arm B pass 1: canonical vocabulary only ---
GRAMMAR_P1 = r'''
root ::= "{" ws "\"individuals\"" ws ":" ws "[" ws idents ws "]" ws "," ws "\"predicates\"" ws ":" ws "[" ws preds ws "]" ws "}"
idents ::= (qident ("," ws qident)*)?
qident ::= "\"" ident "\""
preds ::= (pred ("," ws pred)*)?
pred ::= "{" ws "\"canonical\"" ws ":" ws qident ws "," ws "\"aliases\"" ws ":" ws "[" ws idents ws "]" ws "}"
ident ::= [a-z] [a-z0-9_]*
ws ::= [ \t\n]*
'''
SYSTEM_P1 = """You extract the canonical vocabulary of a short English text. Output JSON only, ultra-compact.
{"individuals": ["rex"], "predicates": [{"canonical": "doctor", "aliases": ["physician"]}]}
Rules:
- individuals: every named person, lowercased.
- predicates: every group/trait/property word needed to formalise the text and question, ONE entry per meaning. Merge synonyms into one entry: canonical is a surface word that appears in the text itself, lowercased, singular; aliases are the other surface forms for the same meaning.
- No formalisation, no premises, vocabulary only. /no_think"""

def prompt_p1(sentences, question):
    body = "\n".join(f"{i}: {s}" for i, s in enumerate(sentences))
    return (f"<|im_start|>system\n{SYSTEM_P1}<|im_end|>\n"
            f"<|im_start|>user\nSentences:\n{body}\nQuestion: {question}"
            f"<|im_end|>\n<|im_start|>assistant\n")

SYSTEM_P2 = """You formalise a short English text into logic premises using ONLY the closed vocabulary given. Output JSON only.
Premise forms: fact "doctor(rex)." / "not surgeon(ben)."; rule "doctor(X) => patient(X)." / "nurse(X) => not careless(X)."
Use ONLY the listed canonical predicates and individuals, exactly as spelled; words in the text that are aliases mean their canonical predicate. Cite each premise with its source sentence index. Formalise the question as {"individual": ..., "predicate": ...} from the vocabulary.
If a sentence cannot be expressed without dropping a qualifier (exception, only, modal, relation, time), omit that premise. If the question has no single individual and predicate, output {"undecidable": true}. /no_think"""

def grammar_p2(individuals, predicates):
    def alts(words):
        return " | ".join(f'"{w}"' for w in words)
    return f'''
root ::= undecidable | full
undecidable ::= "{{" ws "\\"undecidable\\"" ws ":" ws "true" ws "}}"
full ::= "{{" ws "\\"premises\\"" ws ":" ws "[" ws premises ws "]" ws "," ws "\\"query\\"" ws ":" ws query ws "}}"
premises ::= (premise ("," ws premise)*)?
premise ::= "{{" ws "\\"cited\\"" ws ":" ws digit ws "," ws "\\"premise\\"" ws ":" ws "\\"" form "\\"" ws "}}"
form ::= fact | rule
fact ::= ("not ")? pred "(" indiv ")."
rule ::= pred "(X) => " ("not ")? pred "(X)."
query ::= "{{" ws "\\"individual\\"" ws ":" ws "\\"" indiv "\\"" ws "," ws "\\"predicate\\"" ws ":" ws "\\"" pred "\\"" ws "}}"
pred ::= {alts(predicates)}
indiv ::= {alts(individuals)}
digit ::= [0-9]
ws ::= [ \\t\\n]*
'''

def prompt_p2(sentences, question, vocab):
    body = "\n".join(f"{i}: {s}" for i, s in enumerate(sentences))
    v = json.dumps(vocab, separators=(",", ":"))
    return (f"<|im_start|>system\n{SYSTEM_P2}<|im_end|>\n"
            f"<|im_start|>user\nVocabulary: {v}\nSentences:\n{body}\nQuestion: {question}"
            f"<|im_end|>\n<|im_start|>assistant\n")

IDENT = re.compile(r"^[a-z][a-z0-9_]*$")

def valid_vocab(data):
    if not isinstance(data, dict):
        return None
    inds, preds = data.get("individuals"), data.get("predicates")
    if not (isinstance(inds, list) and isinstance(preds, list)):
        return None
    inds = [i for i in inds if isinstance(i, str) and IDENT.match(i)]
    out = []
    for p in preds:
        if isinstance(p, dict) and isinstance(p.get("canonical"), str) \
                and IDENT.match(p["canonical"]):
            aliases = [a for a in p.get("aliases", [])
                       if isinstance(a, str) and IDENT.match(a)]
            out.append({"canonical": p["canonical"], "aliases": aliases})
    inds = sorted(set(inds))
    seen, uniq = set(), []
    for p in out:
        if p["canonical"] not in seen:
            seen.add(p["canonical"]); uniq.append(p)
    if not inds or not uniq or len(inds) > 12 or len(uniq) > 24:
        return None
    return {"individuals": inds, "predicates": uniq}

def gen(llm, prompt, grammar, max_tokens=256):
    out = llm(prompt, max_tokens=max_tokens, temperature=0.0, grammar=grammar)
    tok = out["usage"]["completion_tokens"]
    try:
        return json.loads(out["choices"][0]["text"]), tok
    except Exception:
        return {"_unparsed": True}, tok

def main():
    if os.path.exists(RESULTS):
        sys.exit("refusing: results exist (one-shot)")
    blob = open(CORPUS, "rb").read()
    sha = hashlib.sha256(blob).hexdigest()
    if sha != EXPECTED:
        sys.exit("refusing: fingerprint mismatch")
    items = json.loads(blob)
    assert len(items) == 60
    rows = []
    if os.path.exists(CHECKPOINT):
        ck = json.load(open(CHECKPOINT))
        if ck.get("fingerprint") != sha:
            sys.exit("refusing: checkpoint fingerprint differs")
        rows = ck["rows"]
        print("resuming", len(rows), flush=True)
    done = {r["id"] for r in rows}
    llm = Llama(model_path=MODEL, n_ctx=2048, n_threads=4, seed=0, verbose=False)
    g_a = LlamaGrammar.from_string(GRAMMAR_A)
    g_p1 = LlamaGrammar.from_string(GRAMMAR_P1)
    t0 = time.time()
    for it in items:
        if it["id"] in done:
            continue
        sentences = [p.strip() for p in re.split(r"(?<=[.?!])\s+", it["source"].strip()) if p.strip()]
        try:
            data_a, tok_a = gen(llm, prompt_a(sentences, it["question"]), g_a)
            arms_a, _ = _core.run_item(sentences, data_a, anchoring_violations_document)
            vocab_raw, tok_p1 = gen(llm, prompt_p1(sentences, it["question"]), g_p1, 192)
            vocab = valid_vocab(vocab_raw)
            if vocab is None:
                ans_b, cause_b, ans_b_unc, tok_p2 = "unknown", "pass1_invalid_vocab", "unknown", 0
            else:
                g_p2 = LlamaGrammar.from_string(grammar_p2(
                    vocab["individuals"], [p["canonical"] for p in vocab["predicates"]]))
                data_b, tok_p2 = gen(llm, prompt_p2(sentences, it["question"], vocab), g_p2)
                arms_b, _ = _core.run_item(sentences, data_b, anchoring_violations_document)
                ans_b, cause_b = arms_b["B"]
                ans_b_unc = arms_b["A"][0]
            row = {"id": it["id"], "kind": it["class"], "label": it["truth"],
                   "A": arms_a["B"][0], "A_cause": arms_a["B"][1], "A_unc": arms_a["A"][0],
                   "B": ans_b, "B_cause": cause_b, "B_unc": ans_b_unc,
                   "tok_a": tok_a, "tok_b": tok_p1 + tok_p2}
        except Exception as e:
            cause = f"harness_error:{type(e).__name__}"
            row = {"id": it["id"], "kind": it["class"], "label": it["truth"],
                   "A": "unknown", "A_cause": cause, "A_unc": "unknown",
                   "B": "unknown", "B_cause": cause, "B_unc": "unknown",
                   "tok_a": 0, "tok_b": 0}
        rows.append(row)
        tmp = CHECKPOINT + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"fingerprint": sha, "rows": rows}, f)
        os.replace(tmp, CHECKPOINT)
        if len(rows) % 10 == 0:
            print("done", len(rows), flush=True)
    dec = [r for r in rows if r["label"] in ("yes", "no")]
    und = [r for r in rows if r["label"] == "unknown"]
    def stats(arm):
        return {"asserted": sum(r[arm] in ("yes", "no") for r in rows),
                "errors": sum(r[arm] in ("yes", "no") and r[arm] != r["label"] for r in rows),
                "decidable_correct": sum(r[arm] == r["label"] for r in dec),
                "decidable_n": len(dec),
                "undecidable_abstained": sum(r[arm] == "unknown" for r in und),
                "undecidable_n": len(und),
                "causes": dict(Counter(r[arm + "_cause"].split(":")[0] for r in rows))}
    sa, sb = stats("A"), stats("B")
    pa = sa["decidable_correct"] / len(dec); pb = sb["decidable_correct"] / len(dec)
    c1 = pb >= pa + 0.10
    c2 = sb["errors"] <= sa["errors"]
    c3 = (sb["undecidable_abstained"] / len(und) >= 0.95) if und else False
    verdict = "PASS" if (c1 and c2 and c3) else "FAIL"
    out = {"corpus_sha256": sha, "n": len(rows), "A_onepass_gate": sa,
           "B_twopass_gate": sb, "A_decidable_rate": pa, "B_decidable_rate": pb,
           "underpowered_A_lt_30": pa < 0.30,
           "clauses": {"B_ge_A_plus_10pts": c1, "B_errors_le_A": c2,
                       "B_undecidable_abstention_ge_95": c3},
           "tokens": {"A": sum(r["tok_a"] for r in rows), "B": sum(r["tok_b"] for r in rows)},
           "wall_seconds": round(time.time() - t0, 1), "verdict": verdict}
    with open(RESULTS, "x") as f:
        json.dump(out, f, indent=1)
    if os.path.exists(CHECKPOINT):
        os.remove(CHECKPOINT)
    print(json.dumps(out, indent=1))
    print("VERDICT:", verdict)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
