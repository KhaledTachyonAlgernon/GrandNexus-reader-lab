# Hopfield structural retrieval — result (2026-12-29)

Protocol frozen before measuring:
`lab_reports/2026-12-29-hopfield-protocol.md` (commit 3842766).
Script: `tests_lab/lab_hopfield_retrieval.py` (exit 0 = PASS).
Author-generated templates, regression/mechanics grade, NOT blind,
NOT wild language. Sealed items not used.

## Numbers (48 memory entries, 96 disjoint-vocabulary queries, 8 families)

| arm | top-1 family | recall@3 | MRR |
|---|---|---|---|
| TF-IDF (experience.py, unmodified) | 0.458 (44/96) | 0.458 | 0.490 |
| Embeddings (nomic-embed-text-v1.5 Q4_K_M, local) | 0.177 (17/96) | 0.531 | 0.401 |
| Structural Hopfield (beta=8) | **1.000 (96/96)** | 1.000 | 1.000 |

Per-family top-1: structural 12/12 in all 8 families. TF-IDF ranged
0/12 (exception, paraphrase kills the marker word) to 12/12
(disjunction). Embeddings ranged 0/12 (existential, not-every) to
7/12 (exception): semantic content dominates logical form in the
embedding space, which is exactly the failure mode predicted for
lexical/semantic retrieval of *corrections*.

## Frozen verdict: PASS

- Clause 1, Hopfield >= TF-IDF + 10 pts: 1.000 vs 0.458 — MET.
- Clause 2, Hopfield >= embeddings + 10 pts: 1.000 vs 0.177 — MET.

## Honest reading — why 100% must not be oversold

The structural feature lexicon encodes precisely the distinctions that
define the 8 families, and the templates are clean. A perfect score
therefore shows the encoding *can* carry the structure across disjoint
vocabulary and paraphrased markers; it does not show it survives wild
phrasing, where the false-citation set just showed the gate refusing
66.7% of faithful premises. Modern Hopfield ranking is monotonic in
cosine similarity: the win belongs to the structural encoding, not to
Hopfield dynamics. No downstream proposer effect was measured.

What this does establish, mechanically: for retrieving past corrections
by *kind of logical mistake*, structure-keyed retrieval transfers where
TF-IDF (marker word changed -> 0/12 on exception) and embeddings
(content-dominated) do not, on this template set.

## Next step (separate freeze, not done here)

1. Wild-phrasing retrieval set from a different-family local generator,
   sealed, same arms and margin — the honest version of this test.
2. Only if that passes: downstream test, retrieved corrections as
   proposer examples vs TF-IDF-retrieved vs none, paired, frozen
   criterion on decidable-correct and asserted errors.
