# Combined D + Hopfield-guided retrieval — frozen protocol (2026-12-29)

Frozen BEFORE any generation/measurement for this experiment. Khaled
validated the order and the merges: PRs #11–#15 merged, `main` at
5181b16, no open PR; this branch `astuce/d-hopfield-combined` is cut
from `origin/main` (5181b16). Reader-lab only, English texts, no
spending/paid API, gate/parser/`nexus_logic` frozen, PR validated by
Khaled (no merge by Astuce).

## Context (measured, sealed)

- D back-translation (PR #15): S (guide + <=4 marker-retrieved
  back-translated pairs) decidable-correct 8/38 = 21.1% vs A one-pass
  5/38 = 13.2%, errors 2 = 2, undecidable abstention 20/22 = 90.9%;
  verdict FAIL (+10-point and >=95% abstention clauses missed),
  UNDERPOWERED flag (A < 30%).
- Hopfield structural retrieval (PRs #11, #13): sealed wild-phrasing
  top-1 family match 80/96 = 83.3% vs TF-IDF 61/96 = 63.5% and local
  embeddings 16/96 = 16.7%; verdict PASS. Downstream effect on the
  proposer was explicitly left unmeasured. This experiment measures it.

## Question

Does replacing D's structural-marker exemplar retrieval with Hopfield
structural retrieval (same guide, same exemplar count, same pairs)
improve gate-certified decidable-correct of the specialised proposer
on fresh sealed items?

## Design choice: isolation over compactness

H uses the SAME frozen guide and the SAME exemplar count (4) as S;
only the retrieval method differs. A compact 2-exemplar H was
considered (context-rot awareness) and rejected for this run because
it would confound retrieval method with exemplar count. Context-rot /
exemplar-count effects remain untested by this experiment.

## Arms (paired, same 60 fresh sealed items, Qwen3-4B Q4_K_M, temp 0,
seed 0, n_ctx 2048, 4 threads, grammar max_tokens 256, frozen gate)

- A: exact one-pass contract of holdout v2 / twopass / D arm A
  (system + fewshot + grammar), then gate certification of every
  premise (holdout_v2_core run_item, arm B of that core).
- S: D-specialised arm exactly as the D runner: A plus the frozen
  guide (SHA-256
  `a4027fdcfb77db1ae79aa0d7a54f5b59e23f6d6975892ec0073d1bf3c4dade93`)
  plus at most 4 structural-marker-retrieved back-translated examples
  from the same 45 verified pairs (pairs file SHA-256
  `a29ab95624a144d6c09723637bd8b6655e1bf413aaefd2066e53d0d08eb4738a`;
  chain 8, negated 8, exception 8, only 7, not_every 6, disjunction 8).
  Marker retrieval, tie-breaks and defaults unchanged from D.
- H: identical to S except exemplar selection: Hopfield structural
  retrieval over the same 45 pairs. Each pair is encoded as
  `structural_vec(source, question)` and the item as
  `structural_vec(source, question)` with the frozen FEATURES of
  `tests_lab/lab_hopfield_retrieval.py`; ranking by modern-Hopfield
  attention weight softmax(beta * X q), beta = 8 (as sealed in the
  Hopfield experiments). Selection: walk the Hopfield ranking, take
  at most one exemplar per family in the first pass, until 4
  exemplars; ties in weight keep pairs-file order (stable sort).
  Same guide text, same example rendering, same fewshot, grammar,
  gate and solver as S. No eval labels used by any retrieval.

## TF-IDF control (diagnostic only, stated limitation)

No fourth proposer arm (cost: each specialised arm is hours of CPU).
TF-IDF (ExperienceMemory lexical retrieval over the same pairs,
one-per-family first pass to 4) is computed as a retrieval diagnostic
only: family distribution of its selections and family-set agreement
with S and H selections. Limitation: this experiment cannot attribute
any H-vs-S difference to Hopfield dynamics specifically versus
structural-feature encoding generally, and cannot compare downstream
proposer effect of TF-IDF retrieval. The Hopfield-vs-TF-IDF retrieval
comparison itself rests on the sealed PR #13 result.

Retrieval diagnostics reported (aggregate only): per-arm selected
family counts (S, H, TF-IDF-diagnostic), H/S and H/TF-IDF family-set
exact-match rates, H/S exemplar overlap rate.

## Eval data (sealed)

60 fresh wild items, SmolLM3-3B generator (different family than the
Qwen proposer; Astuce generation prompt disclosed, independence weaker
than an external author), same category plan shape/instructions/label
cycles/validation as twopass and D (40 adversarial 10x4 + 20 faithful
controls), fresh seed base 91000 (D used 73000), ids dh-001..dh-060,
labels by construction instruction, mechanical validation only, no
label audit. Items uninspected; aggregate only; one-shot;
checkpoint/resume; harness crash on an item = paired abstention on
ALL three arms for that item. Corpus fingerprint (SHA-256, label/class
counts, protocol commit, pairs hash, guide hash, criterion) published
in issue #1 BEFORE the run, exactly once (duplicate check incl. page 2
before posting). If the approval card times out and readback shows
nothing posted, STOP before the run and report; never post a duplicate.

## Frozen criterion

PASS iff ALL: (1) H gate-certified decidable-correct >= S + 10 points;
(2) H asserted errors <= S asserted errors; (3) H undecidable
abstention >= 95%. Otherwise FAIL, published as worded.
Power flag (pre-registered): if A decidable-correct < 30% the run is
flagged UNDERPOWERED for absolute levels; the paired H-S difference is
still reported as measured, no gate conclusion.
Descriptive only (no claim): H vs A and S vs A differences, per-arm
asserted/errors/causes, retrieval diagnostics. Costs reported:
prompt+completion tokens and wall time per arm.

## Publication

Verdict comment in issue #1 exactly once (duplicate check incl.
page 2), branch pushed, PR opened to `main`, readback verified.
Negative results published; no tuning between steps; sealed items
never printed or committed; no merge without Khaled.
