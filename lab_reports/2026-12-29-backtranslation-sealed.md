# Back-translation specialised proposer (D) — sealed verdict: FAIL

Protocol frozen before generation: `2026-12-29-backtranslation-protocol.md`
(pre-eval amendments disclosed there). Fingerprint published in issue #1
before run (comment 8188661881), corpus SHA-256
`bfc46312a81921bf9fc0de0c1b199c7404e0888e9a73bce06048ac9f12a17583`,
60 items (yes 19 / no 19 / unknown 22), SmolLM3-3B generator, paired
arms same Qwen3-4B and frozen gate, items uninspected, aggregate only,
one-shot with checkpoint resume after two runtime restarts (at 14/60
and 55/60).

Training pairs by construction: 51 programs, 45 verified pairs
(chain 8, negated 8, exception 8, only 7, not_every 6, disjunction 8),
verification rate 45/130 = 34.6% (mechanical only; semantic fidelity
of wild rewrites not audited beyond surface/marker/order checks, and
spot examples show drift — disclosed). Pairs SHA-256
`a29ab95624a144d6c09723637bd8b6655e1bf413aaefd2066e53d0d08eb4738a`;
guide SHA-256
`a4027fdcfb77db1ae79aa0d7a54f5b59e23f6d6975892ec0073d1bf3c4dade93`.
LoRA/SFT was judged infeasible in this VM (7.8 GiB RAM, 4 CPU, no
torch/transformers, GGUF only) and not attempted; D here is in-context
specialisation only, so this does not refute weight-level training.

## Numbers (gate-certified)

| arm | asserted | errors | decidable-correct | undecidable abstained |
|---|---|---|---|---|
| A one-pass | 7 | 2 | 5/38 (13.2%) | 20/22 (90.9%) |
| S guide + retrieved pairs | 10 | 2 | 8/38 (21.1%) | 20/22 (90.9%) |

Causes A: solver_undecidable 35, gate_refusal 9,
proposer_no_formalisation 9, asserted 7.
Causes S: solver_undecidable 39, gate_refusal 11, asserted 10
(no proposer_no_formalisation, no proposer_undecidable).
Tokens: A prompt 19753 + completion 3708; S prompt 53813 +
completion 4018. Wall (generation calls): A 2300.9s, S 7159.3s.
Retrieval family counts (240 slots): exception 60, only 58,
negated 44, not_every 37, chain 28, disjunction 13.

## Frozen clauses

1. S decidable-correct >= A + 10 pts: 21.1 vs 13.2 (+7.9) — NOT MET.
2. S errors <= A errors: 2 vs 2 — MET.
3. S undecidable abstention >= 95%: 90.9% — NOT MET.

**Verdict: FAIL as worded.** A < 30% flags UNDERPOWERED absolute
levels; paired difference still measured (+7.9 points, +3 items).

## Reading

In-context back-translation specialisation moved the proposer in the
right direction — decidable-correct up, empty formalisations
eliminated, errors unchanged — but by less than the frozen +10-point
bar, and undecidable abstention stayed at 90.9% in both arms (the
guide did not teach abstention on undecidable items; S asserts more
overall). Cost is real: ~2.7x prompt tokens and ~3.1x wall time.
The bottleneck remains representation upstream of the gate
(solver_undecidable 39/60 for S, gate_refusal 11/60). No tuning on
this corpus; regression only now. Weight-level SFT/LoRA on
back-translated pairs remains untested (infeasible in this VM);
A solver/gate-guided repair remains in reserve.
