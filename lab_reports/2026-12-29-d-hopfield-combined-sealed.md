# Combined D + Hopfield-guided retrieval — sealed verdict (2026-12-29)

Protocol frozen before generation:
`lab_reports/2026-12-29-d-hopfield-combined-protocol.md` (branch
`astuce/d-hopfield-combined` @23306fe, from main 5181b16 after PRs
#11–#15 merged at Khaled's validation). Corpus fingerprint
`5e076fca37c25095ddf9c1fdf67f46ca43291da1348431d487465a71a9a7c30e`
published in issue #1 before the run (comment 8196977280). 60 fresh
sealed wild items (SmolLM3-3B, seed base 91000, labels yes 18 / no 21 /
unknown 21), items uninspected, aggregate only, one-shot with
checkpoint/resume across two runtime restarts. Gate/parser/nexus_logic
frozen. Same 45 verified back-translated pairs
(`a29ab956…738a`), same frozen guide (`a4027fdc…de93`), same Qwen3-4B.

Arms paired, gate-certified: A exact one-pass; S D-specialised
(marker retrieval, 4 exemplars); H D guide + Hopfield structural
retrieval (beta=8, 4 exemplars, one-per-family first pass). Only
retrieval differs between S and H. TF-IDF diagnostic only, no fourth
proposer arm (stated limitation).

## Results

| arm | asserted | errors | decidable-correct | undecidable abstained |
|---|---|---|---|---|
| A one-pass | 4 | 3 | 1/39 (2.6%) | 19/21 (90.5%) |
| S D marker | 3 | 1 | 2/39 (5.1%) | 20/21 (95.2%) |
| H D + Hopfield | 5 | 1 | 4/39 (10.3%) | 20/21 (95.2%) |

Paired H−S = +5.13 points; H−A = +7.69, S−A = +2.56 (descriptive).
Causes: solver_undecidable dominates all arms (41/41/43 of 60);
gate_refusal 9/13/10; proposer_no_formalisation 6/3/2.
Retrieval agreement: H/S family-set exact match 15/60, H/TF-IDF 5/60;
H exemplar overlap with S total 60 (avg 1.0 of 4 per item).
Costs: prompt tokens A 19,790 / S 53,685 / H 53,491; wall seconds
A 2,226 / S 6,597 / H 5,072.

## Frozen verdict: FAIL (UNDERPOWERED flag)

1. H >= S + 10 points: +5.13 — NOT MET.
2. H errors <= S errors: 1 vs 1 — MET.
3. H undecidable abstention >= 95%: 95.2% — MET.

A = 2.6% < 30%, so UNDERPOWERED for absolute levels; the paired
difference is reported as measured. Direction is again positive
(H doubles S, quadruples A, no extra errors) but on tiny counts
(4 vs 2 vs 1 decidable-correct) and below the frozen bar. This corpus
was much harder/noisier for every arm than the D corpus (A 13.2%
there, 2.6% here); no absolute-level conclusion. Bottleneck remains
representation upstream of the gate: solver_undecidable on ~70% of
items in every arm. No tuning on this corpus; regression-only now.
