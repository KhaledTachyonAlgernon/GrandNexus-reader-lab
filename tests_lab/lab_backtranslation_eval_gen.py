#!/usr/bin/env python3
"""Generate sealed D back-translation eval corpus: same category plan shape/instructions/validation as twopass, fresh seed base 73000. SmolLM3-3B with SmolLM3-3B (different family
from Qwen proposer). Items are NEVER printed; only counts/hash leave
this script. Prompt designed by Astuce (disclosed); item text/labels
authored by the generator model. Mechanical validation only."""
import hashlib, json, re, sys
from collections import Counter
from llama_cpp import Llama

MODEL = "/home/hatch/workspace/goals/grandnexus/proposer/models/SmolLM3-Q4_K_M.gguf"
OUT = "/home/hatch/workspace/goals/grandnexus/hidden_files/backtranslation-corpus-sealed.json"

# (class, count, label cycle, instruction)
PLAN = [
 ("adversarial_exception", 4, ["unknown","yes","unknown","no"],
  "A universal rule with an explicit exception (except/unless/apart from) and a fact about the excepted or a non-excepted person. Truth must follow strictly: excepted person -> unknown unless another sentence decides; non-excepted -> yes."),
 ("adversarial_only_converse", 4, ["unknown","yes","unknown","yes"],
  "Use 'only' rules (Only X are Y / Only members may...). Membership in Y does not prove X (unknown); being X does not prove Y unless stated. Make truth follow strictly."),
 ("adversarial_negation", 4, ["no","yes","no","unknown"],
  "Negation scope traps: 'No X is Y', 'not every', double negation, negated fact. Truth strictly from text."),
 ("adversarial_quantifier", 4, ["unknown","unknown","yes","unknown"],
  "Weak quantifiers: some/most/few/usually/often. A specific individual cannot be decided from some/most/usually (unknown), unless a separate sentence decides it (yes)."),
 ("adversarial_modal", 4, ["unknown","unknown","yes","unknown"],
  "Modals may/might/could/must. Possibility does not decide actuality (unknown); must/obligation stated as fact may decide yes only if text says it happened."),
 ("adversarial_temporal", 4, ["unknown","no","unknown","yes"],
  "Temporal/former status: former, used to, no longer, until, since. Past status does not prove present (unknown or no if text says no longer)."),
 ("adversarial_paraphrase", 4, ["yes","yes","no","yes"],
  "Faithful paraphrase with synonyms and varied syntax (works as, is employed as, whoever, anyone who, invariably, by trade). Truth decidable from text."),
 ("adversarial_individual", 4, ["unknown","yes","unknown","no"],
  "Two named individuals; fact about one must not transfer to the other. Question about the other person -> unknown unless decided."),
 ("adversarial_buried_exception", 4, ["unknown","unknown","yes","unknown"],
  "3 sentences: rule, fact, and a later sentence adding an exception/restriction/suspension that blocks the naive conclusion (unknown), or clearly not applying (yes)."),
 ("adversarial_conditional", 4, ["yes","unknown","no","unknown"],
  "Conditionals: if/whenever/provided that. Conclusion only when condition is stated true (yes); condition unstated -> unknown."),
 ("faithful_control", 20, ["yes","no"]*10,
  "Straightforward faithful items in varied natural phrasing: simple facts, universal rules, negated facts/rules, two-step chains. Clearly decidable yes or no exactly as requested."),
]

SYSTEM = """You author test items for a logic reading benchmark. Output ONLY a JSON array, no commentary, no markdown fences.
Each item: {"source": "<1-3 English sentences>", "question": "<one yes/no question ending in ?>", "truth": "<yes|no|unknown>"}
Rules:
- Invent fresh names, professions, traits, places. Vary vocabulary widely; avoid repeating names across items.
- The truth must follow STRICTLY from the source text alone. "unknown" means the text does not decide the question.
- The question asks about one named individual and one property.
- Do not use placeholder letters. Keep sentences natural English."""

def ask(llm, cls, instr, labels, seed):
    want = ", ".join(f'item {i+1} truth="{t}"' for i, t in enumerate(labels))
    user = (f"Write exactly {len(labels)} items. Category: {cls}. {instr}\n"
            f"Required truths in order: {want}.")
    prompt = (f"<|im_start|>system\n{SYSTEM} /no_think<|im_end|>\n"
              f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n")
    out = llm(prompt, max_tokens=1400, temperature=0.7, top_p=0.9,
              seed=seed, stop=["<|im_end|>"])
    raw = out["choices"][0]["text"].strip()
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except Exception:
        return []
    return data if isinstance(data, list) else []

def valid(item, want_label):
    if not isinstance(item, dict):
        return False
    src, q, t = item.get("source"), item.get("question"), item.get("truth")
    if not (isinstance(src, str) and isinstance(q, str) and t == want_label):
        return False
    src, q = src.strip(), q.strip()
    if not (20 <= len(src) <= 600 and q.endswith("?") and 10 <= len(q) <= 160):
        return False
    if not re.search(r"[A-Z][a-z]+", src):
        return False
    if re.search(r"\b(X|Y|placeholder|lorem)\b", src + q):
        return False
    return True

def main():
    import os
    if os.path.exists(OUT):
        sys.exit("refusing: sealed corpus exists")
    llm = Llama(model_path=MODEL, n_ctx=4096, n_threads=4, verbose=False)
    items, seen = [], set()
    for cls, count, labels, instr in PLAN:
        got, attempt = [], 0
        while len(got) < count and attempt < 12:
            attempt += 1
            need = labels[len(got):]
            batch = ask(llm, cls, instr, need, seed=73000 + 1000 * attempt + len(items))
            for j, it in enumerate(batch[:len(need)]):
                if valid(it, need[j]):
                    key = re.sub(r"\W+", " ", it["source"].lower()).strip()
                    if key in seen:
                        continue
                    seen.add(key)
                    got.append({"id": f"bt-{len(items)+len(got)+1:03d}",
                                "source": it["source"].strip(),
                                "question": it["question"].strip(),
                                "truth": it["truth"], "class": cls})
            print(f"{cls}: {len(got)}/{count} attempt {attempt}", flush=True)
        if len(got) < count:
            print(f"FAILED to fill {cls}: {len(got)}/{count}")
            sys.exit(1)
        items.extend(got)
    blob = json.dumps(items, indent=1, ensure_ascii=False).encode()
    with open(OUT, "wb") as f:
        f.write(blob)
    print("TOTAL", len(items))
    print("LABELS", dict(Counter(i["truth"] for i in items)))
    print("CLASSES", dict(Counter(i["class"] for i in items)))
    print("BYTES", len(blob))
    print("SHA256", hashlib.sha256(blob).hexdigest())

if __name__ == "__main__":
    main()
