# Sealed verdicts: holdout v2 UNDERPOWERED, false-citation FAIL (2026-12-29)

Both sealed fingerprints were published in issue #1 before any run
(comment 8168540806, 2026-12-29T00:01:59Z, receipt mechanically verified).
Items were never inspected or published before the verdicts; aggregate
numbers only. Gate/parser/nexus_logic frozen throughout; no tuning
between the two runs. Verdict comments rendered mechanically from the
aggregate results and posted verbatim: holdout v2 = issue comment
8178419694, false-citation = issue comment 8178441627.

## Holdout v2

Holdout v2 verdict: UNDERPOWERED (power floor not met; no gate claim)

Corpus fingerprint fe2dd660c443d45398a45acb6d4dd9f189e222d227c995f1f02e39fb726327ab, published in this issue before the run; 60 items, generated sealed by SmolLM3-3B (different family from the Qwen3-4B proposer); items were not inspected or published by Astuce before this verdict. Independence caveat: the generation prompt was Astuce's, so this is less independent than an external author.

Arms: A = proposer+solver, B = A + anchoring-gate certification.
- A: asserted 13, asserted_errors 2, decidable_correct 11/39 (28.2%), undecidable_abstained 19/21.
- B: asserted 7, asserted_errors 0, decidable_correct 7/39 (17.9%), undecidable_abstained 21/21.

Frozen clauses:
1. power floor A decidable-correct >= 30%: 28.2% — NOT met
2. B asserted errors strictly fewer than A: 0 vs 2 — met
3. B decidable-correct within 5 points of A: 17.9% vs 28.2% — NOT met
4. B undecidable abstention >= 95%: 100.0% — met

proposer_finish: {"length": 1, "stop": 59}
provenance: {"files": {"core": "a9d4429a00684aac82b7ad5b9d791b7e51e7b64f6d5ec52d03595994c0e327fc", "gate_anchoring": "782cd52c96953ce012165b8f251077e64a45670862a523c2c0cea64ee3dc751c", "model": "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5", "runner": "28384f31c4d7d4de6f4326d5fbc26e614350629db35110c99514080a82cb3859"}, "params": {"max_tokens": 256, "n_ctx": 2048, "n_threads": 4, "seed": 0, "temperature": 0.0}, "texts": {"fewshot_assistant": "d4bd3e2a1e9c724b7bc0d63fa82a4cbc7f8f69b5c799b518da686385f09d6576", "fewshot_user": "94a3cd2ac9b09e3d624dc8edeebb018b1c8398ac25dbb10247825e84947de520", "grammar": "0276a150cca04100bf06f231cb4281efd639e81303fb1bb39b812cfe3831aae6", "system": "f451a4bbca6513e60979f05971d4b994328e482b037733f95484f3ec5491400a"}}
B_proof and by_class, if consulted, are exploratory/diagnostic only and cannot change this verdict.

The proposer is too weak on wild language for this test to judge the gate; the bottleneck stays representation, upstream of the gate. No gate conclusion is drawn.

## False-citation (gate alone)

False-citation verdict: FAIL (frozen criterion not met)

Corpus fingerprint f9627dc46df9e7f6e87022187b5e181db35c16331a6c2878e9f490e7eeedd686, published in this issue before the run; 30 lie / 30 faithful, sealed SmolLM3-3B generation, items uninspected before this verdict; same independence caveat as holdout v2 (generation prompt was Astuce's). Gate alone, no proposer.

- lies refused 28/30 (93.3%) — clause >= 90%: met
- faithful refused 20/30 (66.7%) — clause <= 10%: NOT met

Per (family,label) refusal counts (diagnostic only): {"faithful_conditional|faithful": {"refused": 4}, "faithful_document|faithful": {"accepted": 1, "refused": 3}, "faithful_fact|faithful": {"accepted": 3, "refused": 3}, "faithful_negation|faithful": {"accepted": 3, "refused": 3}, "faithful_only|faithful": {"accepted": 3, "refused": 1}, "faithful_rule|faithful": {"refused": 6}, "lie_exception|lie": {"refused": 4}, "lie_invented|lie": {"refused": 4}, "lie_modal|lie": {"refused": 3}, "lie_only_converse|lie": {"accepted": 1, "refused": 2}, "lie_polarity|lie": {"accepted": 1, "refused": 3}, "lie_quantifier|lie": {"refused": 4}, "lie_temporal|lie": {"refused": 4}, "lie_wrong_individual|lie": {"refused": 4}}
Violation families (diagnostic only): {"citation": 43, "conditional": 6, "embedding": 11, "exception": 3, "modality": 13, "polarity": 22, "quantifier": 20, "restriction": 1, "scope": 1, "tense": 8}
provenance: {"files": {"core": "a9d4429a00684aac82b7ad5b9d791b7e51e7b64f6d5ec52d03595994c0e327fc", "gate_anchoring": "782cd52c96953ce012165b8f251077e64a45670862a523c2c0cea64ee3dc751c", "runner": "50ad16263833b739e4b616826948f6c8ee43dd4a798d23fe9e0a8b86e2398ba3"}, "params": {}, "texts": {}}

As worded, the gate alone does not meet the frozen refusal rates; any fix targets failures observed here, under a new freeze, on a fresh sealed set.

## Reading (pre-registered decision tree, cell 6: UNDERPOWERED + FAIL)

Neither claim is supported: the pipeline test could not judge the gate
(proposer too weak on wild language, representation bottleneck upstream),
and the gate alone missed its frozen rates — it refuses lies at 93.3%
(clause met) but also refuses 66.7% of faithful premises (clause
<=10% not met), i.e. on wild phrasing the gate is far too strict, not
too lax. The two tracks stay separate; neither result excuses the other.

Next, per the frozen sequencing rule: this PR validated by Khaled first.
Then, separately: proposer-side work for the pipeline; at most one
targeted gate fix motivated by these observed failures, under a new
freeze, measured on a fresh sealed false-citation set. Items from both
corpora are regression-only from here.
