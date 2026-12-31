# R2 repair (gate+solver feedback) — sealed verdict (2026-12-31)

Protocol frozen before generation:
`lab_reports/2026-12-30-r2-repair-protocol.md`. Corpus SHA-256
`a6eb344cf4e334f5a28c25a2ea8a96e16a146ee7835d6e28cabdf8c186c4ce92`,
fingerprint published in issue #1 before the run (2026-12-30T21:00:59Z).
n=120, items uninspected, aggregate only, one-shot, no tuning on eval
items. No UNDERPOWERED escape: all quantities reported regardless.
Gate/parser/nexus_logic frozen throughout. Bar +5 points, chosen by
Khaled on 2026-12-30 (R2 over R1).

Arms paired, gate-certified: H = D guide + Hopfield structural
retrieval; HR = H + R2 repair loop (gate+solver feedback, frozen gate
still certifying).

## Results

| arm | asserted | errors | decidable-correct | undecidable abstained |
|---|---|---|---|---|
| H | 11 | 0 | 11/80 (13.8%, Wilson 95% [7.9%, 23.0%]) | 40/40 |
| HR | 19 | 5 | 14/80 (17.5%) | 37/40 (92.5%) |

Paired HR−H = +3.75 points (95% CI [-0.41, +7.91]). Discordant
(decidable): both 11, H-only 0, HR-only 3, neither 66 (net +3 items).
Causes H: asserted_correct 11, gate_refusal 26,
proposer_no_formalisation 7, solver_undecidable 76.
Causes HR: asserted_correct 14, asserted_error 5,
proposer_no_formalisation 7, repair_exhausted 94.
Repair triggered on 102/120 items (rounds 0: 18, 1: 85, 2: 17;
feedback gate_refusal 193, solver_undecidable 90).
Cost H: 120 proposer calls, 106,870 prompt / 8,523 completion tokens,
7,910.1s. Cost HR: 239 proposer calls, 236,567 / 16,984 tokens,
13,530.6s (~2x calls).

## Frozen verdict: FAIL (all three clauses missed)

1. HR >= H + 5 points: +3.75 — NOT MET.
2. HR errors <= H errors: 5 vs 0 — NOT MET.
3. HR undecidable abstention >= 95%: 92.5% — NOT MET.

Reading: repair buys +3 decidable-correct at the price of 5 asserted
errors and 3 lost abstentions. It converts silence into assertions,
some wrong, and those errors passed the frozen gate. The binding
failure is the error clause, not coverage. Bottleneck remains
representation upstream of the gate (solver_undecidable 76/120 in H).
Sealed corpus is regression-only from now on; no tuning on it.
