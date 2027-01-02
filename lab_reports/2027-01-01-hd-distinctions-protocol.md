# Distinction-first (HD) — sealed protocol (FROZEN 2027-01-01)

Status: FROZEN before generation. Khaled delegated the post-R2
direction choice (2027-01-01), Astuce chose option 1 representation
first / missing distinctions, and Khaled validated it the same day
("Representation d'abord : distinctions manquantes alors je valide
aussi"). This protocol is committed on branch `astuce/hd-distinctions`
(cut from `main` 8df8b5e, PR #17 merged) BEFORE any corpus generation.
Corpus fingerprint published in issue #1 before the run; runner
refuses to start without a verified publication receipt.
Reader-lab only, English texts, no spending/paid API,
gate/parser/`nexus_logic` frozen, no hand-built families, no tuning
on any sealed corpus (all past sealed corpora are regression-only).
Negative results published; PR validated by Khaled.

## Harness pins (recorded at freeze, before generation)

- Runner `run_hd_distinctions.py` SHA-256
  `807b929867e81744a5913b0149f654b401bbea4bcb7301c22be40e0b1de6f6c6`
- Generator `generate_hd_eval.py` SHA-256
  `598f0d9e8d46de6b8670f8c7b1c6becf52acd6550fefce3aef86198b69ab6143`
- Verdict renderer `render_hd_verdict.py` SHA-256
  `68e9006d99f6bfb4c206c485e6ef3eec268ec85743a2a7797e10431fab34f856`
- Chunk-resume wrapper `hd_chunk_resume.py` SHA-256
  `f6bfdc5e10e125eacd1f3f51d50900a405f958c025c0239c87e8f86dc0a5746e`
  (infra only: same runner pipeline, hashes, lock, receipt guard,
  model and decoding; foreground chunks sized from measured pace)
- Pairs SHA-256
  `a29ab95624a144d6c09723637bd8b6655e1bf413aaefd2066e53d0d08eb4738a`
- Guide SHA-256
  `a4027fdcfb77db1ae79aa0d7a54f5b59e23f6d6975892ec0073d1bf3c4dade93`
- Distinction instruction SHA-256
  `badae628f806441b91f00028090e16fdead77b54646b48460abde611436337f5`
- Distinction grammar SHA-256
  `0d257653db387b17cba9415f171c422efc6250fb9ef60b4e996612ffd8187f69`
  (grammar compiles; up to 3 candidates, exactly 2 readings each,
  1-3 premises per reading; distinction call max_tokens 512,
  temperature 0, same Qwen3-4B Q4_K_M, n_ctx 2048, 4 threads, seed 0)
- Generation: SmolLM3-3B, fresh seed base 173000 disclosed here
  before generation (R2 used 127000), generation prompt SHA-256
  `a1ff54a88bcec10482198446eade457ef663362704e642a8e7765b2ac0e9b8ae`,
  seed commitment
  `004383ea48e7c6de507aa8e4bb7ad2c45a2e29414872fdaca8d8bdc1b788ea16`
- Synthetic dry-run through the real runner entry point passed
  before generation (decision paths, checkpoint/resume, one-shot
  refusal, wrong-fingerprint refusal, no item leak in results;
  mechanics only). Renderer synthetic self-tests 5/5, including
  tampered/fingerprint-mismatch refusal. Decision-rule toy 9/9.
- Mechanical candidate handling frozen in the runner: duplicate
  sentence_index, identical readings, wrong citation index, invalid
  premise form or schema shape are discarded and counted, never
  repaired. Alternatives from all kept candidates form one list for
  the decision rule; sibling_refused is per candidate pair.

## Why this, in one line

R2 measured the failure this attacks: pushing the proposer to assert
more (repair) bought +3 correct at the price of 5 asserted errors
through the frozen gate. HD pushes the proposer to enumerate what
the source leaves open instead, and asserts only when the verdict
survives every gate-certified reading — coverage bought by
invariance, not by insistence.

## Claim under test

On fresh wild items, adding a distinction-enumeration turn to the
H pipeline (D guide + Hopfield retrieval + frozen gate) increases
decidable-correct answers without increasing asserted errors,
because (i) some solver-undecidable items become decidable under
every certified reading of the ambiguous sentence, or under the
only reading the gate certifies; and (ii) some H assertions that a
certified alternative reading would flip are withheld instead of
asserted wrong. If neither happens at the frozen bar, the claim is
false as worded and is published as FAIL.

## Arms (paired, identical initial H output per item)

Same proposer and decoding as R2 (Qwen3-4B Q4_K_M, temp 0, seed 0,
n_ctx 2048, 4 threads, grammar-constrained JSON), same frozen D
guide, same 45 verified pairs, same Hopfield retrieval (beta=8),
same frozen gate (`anchoring_violations_document`), same solver and
query rules. Harness pins to be recorded at freeze time.

- H: exactly the H arm of R2/PR #17. One proposer call, gate
  certification of every premise, solver verdict or abstention.
- HD: H + one distinction turn, triggered only when the H cause is
  `solver_undecidable` or H asserted a verdict (the two places a
  missing distinction can change the outcome; `gate_refusal`-only
  items are NOT triggered — that is the narrower-repair option,
  kept in reserve, and mixing triggers would confound attribution).
  HD starts from the identical initial H output (paired-integrity
  hash, as in R2). No second distinction round. No repair feedback:
  the turn never sees a gate refusal family, a solver notice, a
  truth label, or an expected answer.

## The distinction turn (the only new component)

Input: the source sentences (indexed), the question, and the
initial H formalisation. Frozen instruction (hash above; verbatim):

> Do not answer the question. For each source sentence whose
> reading could change the answer, list the distinct readings the
> sentence leaves open. For each such sentence give at most two
> readings. Each reading is a set of premises in the same premise
> forms as before, each citing that sentence index. Readings of one
> sentence must differ in what they forbid or leave possible, not
> merely in wording. If a sentence has only one possible reading,
> do not list it. Output JSON only, in the schema given. /no_think

Output schema (grammar-constrained): up to 3 sentences, each
`{sentence_index, readings: [ {premises: [...]}, {premises: [...]} ]}`
with 1-3 premises per reading. A candidate with one reading, or two
identical readings, is discarded mechanically (cause counted, not
repaired). The proposer names no dimension from any catalogue: the
distinction is whatever pair of readings it produces. This is the
discovery part — no family list is given to the proposer or used by
the harness.

## Certification and decision rule (frozen, mechanical)

For each candidate sentence, each reading is substituted into the H
premise set (premises citing that sentence are replaced by the
reading's premises; if H had none citing it, they are added) and
the resulting set must pass the frozen gate document check in full.
A reading that fails is not certified. The solver then evaluates
the query under each certified reading set, plus under the original
H set. Decision, exactly one of:

1. `hd_invariant_assert`: at least one certified alternative exists,
   every certified alternative yields the same asserted verdict,
   and H either asserted that same verdict or was undecidable ->
   assert it. (Gain case: H was solver-undecidable, all readings
   decide the same way. The original H set being undecidable does
   not block invariance among the readings; an H assertion that
   differs does, via rule 3.)
2. `hd_gate_discriminated_assert`: exactly one reading of a
   candidate sentence is certified, the other gate-refused, and
   that certified set asserts -> assert its verdict. (The gate,
   not the proposer, selected the reading.)
3. `hd_open_abstain`: certified sets disagree on the verdict, or
   one asserts while another is undecidable -> abstain, cause
   `distinction_open`. (Sacrifice case: H asserted, a certified
   alternative flips or undecides it.)
4. `hd_fallback`: no certified alternative (no candidate, all
   discarded, or all gate-refused) -> HD verdict = H verdict,
   cause recorded as fallback with sub-cause. Fallback can neither
   gain nor lose against H; it is reported so the yield of the
   mechanism is visible.

An HD assertion that is wrong counts as an asserted error in HD,
full stop. Harness crash on an item = paired abstention on both
arms, cause `harness_error:<type>`, visible in aggregates.

## Eval data (sealed, fresh)

120 fresh wild items, SmolLM3-3B generator (different family than
the Qwen proposer; Astuce generation prompt disclosed, independence
weaker than an external author), same category plan and label
cycles as R2 (80 decidable / 40 undecidable by construction),
fresh seed base 173000 disclosed above before generation,
seed commitment + generation-prompt hash recorded above, chunked
generation with rejection log hashed and published with the corpus
fingerprint, mechanical validation only, no label audit. Items
uninspected; aggregate only; one-shot (results-exist refusal + run
lock); checkpoint/resume with manifest + digest guard;
paired-integrity check before verdict rendering. Synthetic dry-run
through the real runner entry point (wrong fingerprint refused,
one-shot refused, tampered verdict refused, decision-rule paths
1-4 exercised on toys) must pass before generation. The decision
rule mechanics toy (`distinction_decision_toy.py`, author toys,
mechanics only) is a pre-freeze check, not a measurement.

## Frozen criterion (power-calibrated, raw counts)

PASS iff ALL:
(a) paired decidable-correct difference HD - H >= +5 points,
    computed on the realised decidable_n (at 80 decidable: >= 4 net
    decidable-correct items);
(b) HD asserted errors <= H asserted errors (at the R2 H level of
    0 errors, this means HD must assert zero errors);
(c) HD undecidable abstention >= 95% (at 40 undecidable: >= 38/40).

Power, from the 2026-12-30 analysis: a +5-point bar at ~80
decidable passes ~95% if the true effect is +10 points (8 net
items, the effect worth detecting for a new architecture piece),
~55% if it is exactly +5, false-pass ~9% under paired rho=0.5.
The bar is deliberately set below the target effect so the
criterion measures evidence, not a coin flip at its own effect
size. No UNDERPOWERED escape: raw counts, discordant pairs
(both / H-only / HD-only / neither, decidable items), paired 95%
interval, H level with Wilson interval, per-arm
asserted/errors/causes, distinction yield (triggered / candidates /
certified pairs / invariant asserts / gate-discriminated asserts /
open abstentions / fallbacks by sub-cause), and cost per arm
(proposer calls, tokens, wall; HD includes the shared initial call
plus the distinction call, cost-per-correct stated separately) are
reported regardless of verdict.

## Estimate (from R2 measured pace)

Trigger pool estimated from R2 H causes: solver_undecidable 76/120
+ asserted 11/120 = ~87/120 distinction calls, one round only
(R2 repair used 119 extra calls). Total ~207 proposer calls vs
R2's 239, but distinction outputs are longer than repair outputs.
Generation ~40 min; run ~6-8 h wall, checkpointed per item,
resumable identically after VM restarts (foreground chunks sized
from measured pace, per the laboratory skill). Verdict rendered
mechanically; publication only when Khaled is present for cards.

## Publication and cards (minimum count, gaps named)

Sequence, reader-lab only, duplicate check before every write:
1. Fingerprint comment in issue #1 (1 card) — before the run;
   if it expires unclicked and readback shows nothing posted, STOP
   before the run and report; never duplicate.
2. [gap: generation already done before card 1; run ~6-8 h]
3. Verdict comment in issue #1 (1 card) — only when Khaled present.
4. Branch creation (1 card), snapshot push of protocol + sealed
   report (1 card), PR open to `main` (1 card), readbacks verified.
5. Merge (1 card) only on Khaled's validation or his delegation
   for this PR.
Minimum 6 cards across the sequence, in two sittings (card 1, then
cards 3-5, then 6). No card fired into absence.

## What would change my mind / reserve

- If HD gains coverage but clause (b) fails, distinction
  enumeration as prompted does not protect against false assertion
  either, and the next lever is weights (LoRA/SFT, infeasible in
  this VM) or a stronger proposer — not another prompt turn.
- If yield is near zero (most triggers fall back), the proposer
  cannot enumerate readings it cannot formalise, and
  representation must be attacked below the proposer.
- Narrower error-budgeted repair (gate_refusal trigger only)
  remains in reserve, unmixed with this test.
