# Two-pass closed-vocabulary translator — frozen protocol (2026-12-29)

Frozen BEFORE generation/measurement. Khaled order: Hopfield sealed ->
B two-pass -> A repair -> D back-translation only if plateau.

## Question
Does splitting formalisation into (1) canonical vocabulary extraction and
(2) formalisation over a CLOSED vocabulary (grammar-constrained to the
canonical identifiers) improve gate-certified decidable-correct over the
current one-pass contract, same proposer Qwen3-4B, same frozen gate?

Motivation: holdout v2 UNDERPOWERED (one-pass+gate 7/39 decidable-correct,
0 errors; uncertified 11/39, 2 errors); false-citation FAIL gate too
strict on wild phrasing (faithful refused 66.7%). Naming variants
(lives vs lives_in, synonym splits) break solver chaining and anchoring.

## Arms (paired, same items, same model, temp 0, seed 0)
- A: one-pass contract exactly as holdout v2 (system/fewshot/grammar),
  then frozen gate certification of every premise.
- B: pass 1 extracts canonical vocabulary ONLY, ultra-compact JSON:
  individuals [lowercase names], predicates [{canonical, aliases[]}];
  canonical MUST be a surface word attested in the text (lowercase,
  singular) so anchoring can still find it; synonyms merged to it.
  Pass 2 formalises with a GBNF grammar whose identifiers are ONLY the
  canonical individuals/predicates from pass 1 (closed vocabulary),
  same premise forms/citations/query, then same frozen gate.
- Uncertified answers recorded diagnostic only, both arms.
- Cost reported: completion tokens + wall time per arm (B = 2 calls).

## Data (sealed)
60 wild items, SmolLM3-3B generator (different family), same category
plan shape as holdout v2 (40 adversarial 10x4 + 20 faithful), fresh
generation, labels yes/no/unknown by construction instruction,
mechanical validation only, Astuce prompt disclosed, no label audit.
Fingerprint in issue #1 before run; items uninspected; aggregate only;
one-shot; checkpoint/resume; harness crash = paired abstention both arms.

## Frozen criterion
PASS iff ALL: (1) B gate-certified decidable-correct >= A + 10 points;
(2) B asserted errors <= A asserted errors; (3) B undecidable
abstention >= 95%. Otherwise FAIL, published.
Power note (pre-registered): if A decidable-correct < 30% the run is
flagged UNDERPOWERED for absolute levels; the paired B-A difference is
still reported as measured, no gate conclusion.
Gate/parser/nexus_logic frozen, no tuning between arms/steps.
