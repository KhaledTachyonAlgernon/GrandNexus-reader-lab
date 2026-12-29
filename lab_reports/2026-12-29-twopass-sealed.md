# Two-pass closed-vocabulary translator (B) — sealed verdict: FAIL

Protocol frozen before generation: `2026-12-29-twopass-protocol.md`.
Fingerprint published in issue #1 before run (comment 8181725122),
SHA-256 `4a51a3f3b22e3b91d5b738cf843d9a3857dafdfd8e4b062738406719fbfac94c`.
60 items (yes 12 / no 27 / unknown 21), SmolLM3-3B generator, paired
arms same Qwen3-4B and frozen gate, items uninspected, aggregate only,
one-shot with checkpoint resume after a runtime restart at 24/60.
Verdict comment rendered but its approval card timed out; not yet posted
in issue #1 at report time.

## Numbers (gate-certified)

| arm | asserted | errors | decidable-correct | undecidable abstained |
|---|---|---|---|---|
| A one-pass | 2 | 0 | 2/39 (5.1%) | 21/21 |
| B two-pass closed-vocab | 2 | 1 | 1/39 (2.6%) | 20/21 (95.2%) |

Causes A: solver_undecidable 42, gate_refusal 6,
proposer_no_formalisation 10, asserted 2.
Causes B: proposer_undecidable 51, pass1_invalid_vocab 7, asserted 2.
Tokens: A 4427, B 4907 (pass1+pass2).

## Frozen clauses

1. B decidable-correct >= A + 10 pts: 2.6 vs 5.1 — NOT MET.
2. B errors <= A errors: 1 vs 0 — NOT MET.
3. B undecidable abstention >= 95%: 95.2% — MET.

**Verdict: FAIL as worded.** A < 30% flags UNDERPOWERED absolute levels;
paired difference still measured and negative.

## Reading

Closed vocabulary did not help this proposer: pass 2 mostly escaped via
`undecidable` (51/60) and pass-1 vocabulary was invalid on 7/60. The
bottleneck remains representation/proposer upstream of the gate; A also
collapsed versus holdout v2 (2/39 vs 7/39 certified), so this corpus is
harder or noisier — no absolute-level conclusion. No tuning on this
corpus; regression only now. Next per Khaled's order: A solver-guided
repair, D back-translation only if plateau.
