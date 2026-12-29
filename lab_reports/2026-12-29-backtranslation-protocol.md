# Back-translation specialised proposer (D) — frozen protocol (2026-12-29)

Frozen BEFORE any D generation/measurement. Khaled order Hopfield -> B
two-pass -> A repair -> D; Astuce chose D, skipping A, after B sealed
FAIL (issue #1 comment 8186745681, PR #14: A one-pass+gate 2/39,
B 1/39, B proposer_undecidable 51/60). Reader-lab only, English,
no spending/paid API, gate/parser/nexus_logic frozen, PR validated
by Khaled (no merge by Astuce). Branch `astuce/backtranslation-d`
stacked on the twopass branch (origin/main 6d67564 state).

## Feasibility note (honest, pre-registered)

LoRA/SFT fine-tuning is judged infeasible in this VM (7.8 GiB RAM,
4 CPU, no torch/transformers, GGUF-only models) and is NOT attempted:
no multi-GB torch install, no training run. D here is the in-context
form of specialisation: a frozen ultra-compact guide plus retrieved
back-translated training examples in the prompt, same Qwen3-4B weights.
A negative result therefore does not refute weight-level SFT/LoRA.

## Question

Does specialising the one-pass proposer in context — guide + retrieved
wild-text -> exact-program examples whose labels are known by
construction (back-translation) — improve gate-certified
decidable-correct over the exact one-pass baseline, same model, same
grammar, same frozen gate, paired on fresh sealed items?

## Training pairs by construction (guide material only)

48 programs generated programmatically (seed 20261229), 6 families x 8,
disjoint name/predicate pools per family (asserted in code):
(1) fact+rule chain (half two-step), (2) negated fact / negated rule
consequent, (3) exception-shaped omit-qualifier (rule with
except/unless is omitted whole, fact kept), (4) only/converse
(Only p are q = q(X) => p(X); half decidable, half converse-unknown),
(5) not-every omit-qualifier (fact kept), (6) disjunction-omit
(or-sentence omitted, rule kept). Each program is back-translated to
wild English by local SmolLM3-3B (temp 0.7, Astuce prompt disclosed in
the generation script; generator+prompt bias disclosed): natural
2-3 sentences in the specified order + one question, required name and
predicate surface words present. Mechanical verification only:
schema/length, name surface presence, every predicate surface presence
(singular or plural), family qualifier marker presence, per-sentence
role checks (order), no formal notation. Unverified candidates are
discarded and retried (one program per generator call — batching
collapsed sentences in a pre-eval probe with 0 verified pairs, so
pair generation was restarted clean — max 6 attempts per program). Minimum to proceed: >= 6 verified pairs per family. Amendment
(pre-eval, after first pair generation gave 43/48 with not_every 4/8,
verification rate 35.5%): families below the minimum get supplementary
constructed programs of the same family design (fresh names,
within-family predicate reuse, max 8 extra programs per family, same
generator/verification/attempt cap) until the minimum is met; if still
below, stop and report, no eval. Guide/criterion/eval unchanged. Pairs (wild text -> exact program JSON,
no truth label shown to the proposer) are training/guide material
only, never eval items; verified-pair count and verification rate
(verified / candidates returned) are reported. The pairs file hash is
published with the eval fingerprint.

## Arms (paired, same items, Qwen3-4B Q4_K_M, temp 0, seed 0,
n_ctx 2048, 4 threads, grammar max_tokens 256, frozen gate)

- A: exact one-pass contract of holdout v2 / twopass arm A
  (system + fewshot + grammar), then gate certification of every
  premise (holdout_v2_core run_item, arm B of that core).
- S: identical to A except the system prompt gains the frozen guide
  below plus at most 4 retrieved back-translated examples
  (text -> exact output JSON). Same fewshot, grammar, gate, solver.
  Retrieval is structural-marker based (Hopfield-style, no eval label
  leakage): markers in the item text (except/unless/only/not-every/
  negation/or/every/modal/quantifier/temporal/conditional) score
  training families; deterministic tie-break by family specificity (exception > only >
  not_every > disjunction > negated > chain) then pair id; at most one
  example per family in the first pass; no-marker items get the first
  verified chain/negated/only/exception exemplars. Retrieval code and
  guide are frozen in this protocol / runner before eval generation;
  no training/guide tuning on eval items, ever.

Frozen guide text (verbatim in runner):

GUIDE (distilled from back-translated training pairs):
- Always formalise every expressible sentence; never output undecidable just because the answer is unknown. Omit only the inexpressible sentence; the solver returns unknown.
- Reuse one exact surface word (lowercase singular) per meaning in fact, rule and query; never switch to a synonym.
- Fact+rule: include both with the same predicate spelling so they chain. Cite each sentence index.
- Negation: "not p(a)." / "p(X) => not q(X)." — keep polarity.
- Exception/unless/not every/some/most/may/former/or: omit that whole sentence, keep the rest; never drop the qualifier and keep the rule.
- Only p are q means q(X) => p(X), never p(X) => q(X).
- A fact about one person never transfers to another.
Examples (text -> exact output):

## Eval data (sealed)

60 fresh wild items, SmolLM3-3B generator (different family), same
category plan shape as twopass (40 adversarial 10x4 + 20 faithful,
same instructions/label cycles/validation), fresh seed base 73000,
ids bt-001..bt-060, labels by construction instruction, mechanical
validation only, Astuce prompt disclosed, no label audit. Items
uninspected; aggregate only; one-shot; checkpoint/resume;
harness crash = paired abstention both arms. Corpus fingerprint
(SHA-256, label/class counts, protocol commit, training-pairs hash,
guide hash, criterion) published in issue #1 BEFORE the run, exactly
once (duplicate check incl. page 2 before posting). If the approval
card times out and readback shows nothing posted, STOP before the
run and report the checkpoint; never post a duplicate.

## Frozen criterion

PASS iff ALL: (1) S gate-certified decidable-correct >= A + 10 points;
(2) S asserted errors <= A asserted errors; (3) S undecidable
abstention >= 95%. Otherwise FAIL, published as worded.
Power flag (pre-registered): if A decidable-correct < 30% the run is
flagged UNDERPOWERED for absolute levels; the paired S-A difference is
still reported as measured, no gate conclusion.
Costs reported: completion+prompt tokens and wall time per arm,
training pair counts/verification rate, retrieval family counts.

## Publication

Verdict comment in issue #1 exactly once (duplicate check incl.
page 2), branch pushed, PR opened (stacked on twopass branch),
readback verified. Negative results published; no tuning between
steps; sealed items never printed or committed.
