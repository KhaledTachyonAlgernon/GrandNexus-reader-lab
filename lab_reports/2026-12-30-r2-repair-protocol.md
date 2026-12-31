# R2 repair (gate + solver feedback) — frozen protocol (2026-12-30)

Frozen BEFORE any generation/measurement for this experiment. Khaled
validated PR #16 (merged into `main` at e0e5497, 2026-12-30) and
chose R2 repair with a +5-point bar. This branch `astuce/r2-repair`
is cut from `origin/main` (e0e5497). Reader-lab only, English texts,
no spending/paid API, gate/parser/`nexus_logic` frozen, PR validated
by Khaled (no merge by Astuce). Negative results published; sealed
corpus regression-only after the verdict.

## Context (measured, sealed)

- Combined D+Hopfield (PR #16): H (D guide + Hopfield retrieval)
  decidable-correct 4/39 = 10.3%, errors 1, undecidable abstention
  20/21 = 95.2%; causes solver_undecidable 43/60, gate_refusal 10/60,
  asserted 5/60, proposer_no_formalisation 2/60. Verdict FAIL
  (UNDERPOWERED flag on the dropped A arm).
- Ceiling check: gate-refusal-only repair (R1) can touch at most
  10/60 items. R2 also feeds back solver-undecidable, trigger pool
  53/60, attacking the measured bottleneck (representation upstream
  of the gate) while the frozen gate still certifies every assertion.
- Power: the old +10-point clause passes only ~50-56% even when the
  true effect is exactly +10, at any n (effect size conflated with
  evidence). At ~80 decidable items a +5-point bar passes ~95% if the
  true effect is +10, ~55% if it is exactly +5, false-pass ~9% under
  a paired correlation rho=0.5 assumption (discordant counts are
  recorded this time, so the reported interval needs no rho). +5
  points at 80 decidable = 4 net decidable-correct items; the exact
  threshold is computed on the realised decidable_n.

## Arms (paired, identical initial H output per item)

Qwen3-4B Q4_K_M proposer, temp 0, seed 0, n_ctx 2048, 4 threads,
grammar max_tokens 256, `use_mmap=False` (harness infra only, as in
the D+Hopfield runner), frozen gate
(`anchoring_violations_document`), same solver/query rules.

- H: exactly the H arm of PR #16 — one-pass system + frozen D guide
  (SHA-256
  `a4027fdcfb77db1ae79aa0d7a54f5b59e23f6d6975892ec0073d1bf3c4dade93`)
  + 4 Hopfield-retrieved exemplars (beta=8, one-per-family first
  pass, stable ties) from the same 45 verified pairs (pairs file
  SHA-256
  `a29ab95624a144d6c09723637bd8b6655e1bf413aaefd2066e53d0d08eb4738a`),
  then gate certification of every premise.
- HR: H + repair R2. HR starts from the identical initial H proposer
  output (paired integrity guard hashes it in both arms). Repair
  triggers only when the current cause is `gate_refusal` and/or
  `solver_undecidable` (proposer_no_formalisation /
  proposer_undecidable / schema_error do not trigger). Max 2 repair
  rounds per item; final premises must pass the same frozen gate.

## Repair feedback (whitelist-audited before sealing)

Feedback payloads are built whitelist-only and re-audited before
being shown to the proposer (`repair_feedback_audit.py`): for each
refused premise, only the refused premise itself, its cited sentence
index, and the refusal family word (the frozen gate's violation
prefix; the gate's detail text after the colon is never fed back);
plus, when the solver could not decide, the fixed notice "The solver
could not reach a conclusion from the current premises. You may add
or revise premises; every premise must cite its source sentence."
Never a truth label, never an expected answer, never other items.
The family whitelist follows the gate's actual vocabulary at e0e5497
(assertion, citation, conditional, contradiction, coreference,
degree, direction, disjunction, embedding, exception, injection,
modality, negation, polarity, quantifier, restriction, scope, tense,
citation_missing, citation_mismatch); the overnight draft list was
narrower than the gate, and mapping real families onto wrong labels
would mislead the proposer, so the whitelist was extended before any
generation and is frozen here.

Repair turn: same system/fewshot/original user turn as H, the
previous formalisation as the assistant turn, then this frozen
instruction (SHA-256
`21d3240f2f3a4dc29d94ad7fcca43cd4deda84a1b598103bfb848218ab04ef05`),
with `{feedback}` replaced by the audited lines
(`- Premise "<premise>" citing sentence <i> was refused (family:
<family>).` and/or `- <solver notice>`):

> Revise your formalisation above.
> Feedback from the certification step:
> {feedback}
> You may add premises, revise premises, re-cite a premise to a
> different sentence, or omit a premise. Every premise must cite its
> source sentence index and follow the same premise forms. Formalise
> faithfully: omit a sentence that cannot be expressed without
> dropping a qualifier rather than dropping the qualifier. Output
> JSON only, in exactly the same schema as before. /no_think

Terminal causes extend the taxonomy: `repair_omitted` (repair output
has no usable premises), `repair_exhausted` (premise+query set
repeats an earlier set, or 2 rounds spent still triggered); the
underlying final cause is recorded separately. A repaired assertion
that is wrong counts as an asserted error in HR, full stop. Harness
crash on an item = paired abstention on both arms, cause
`harness_error:<type>`, visible in aggregates.

## Eval data (sealed)

120 fresh wild items, SmolLM3-3B generator (different family than the
Qwen proposer; Astuce generation prompt disclosed, independence
weaker than an external author), category plan/instructions/label
cycles of twopass/D/D+Hopfield doubled: 10 adversarial classes x8 +
40 faithful controls, ids r2-001..r2-120, labels by construction
instruction (80 decidable / 40 undecidable by the frozen cycles),
mechanical validation only, no label audit. Generation requests are
chunked at <=8 items; candidates are validated slot-sequentially
against the next unfilled label slot; every returned candidate is
rejection-logged by SHA-256 with disposition kept/rejected + frozen
reason (schema_invalid, empty_field, duplicate_hash, non_english,
surplus_beyond_quota); the log hash is published with the corpus
fingerprint. Fresh seed base 127000, disclosed here before generation
(pre-registration); seed commitment (seed_commitment_guard,
SHA-256 over domain|seed|prompt_sha256|SmolLM3-3B|Qwen3-4B|120) =
`0b9be96581312c2f03702a3866bca7f8b75d5927181899c646725607f07ff756`,
generation prompt SHA-256 =
`a1ff54a88bcec10482198446eade457ef663362704e642a8e7765b2ac0e9b8ae`.
If generation fails to fill a chunk in 12 attempts, stop and report;
never re-roll the seed. Items uninspected; aggregate only; one-shot
(results-exist refusal + run lock); checkpoint/resume with manifest
+ digest guard; paired-integrity check before any verdict rendering.

Harness pins (SHA-256, laboratory hidden_files, frozen with this
protocol): runner `run_r2_repair.py`
`d1ad3eb4a46ee849d7389286f179b9d254491be50356b9fa0c0770fa21734224`;
generator `generate_r2_repair_eval.py`
`964ae3cc128849984624a35c56c0e063b1ff036d5b28a20fdc633ff86d1eccf7`;
`repair_feedback_audit.py`
`bf7cbe0fb48066e786a5f4a991ba418fee4f518eb4ee8a6356748bd8e1438e3b`;
`paired_run_integrity.py`
`a1511c8b6bd8dafc6323c776f46ea17cf17df54e64828102ece53c29076d5a72`;
`checkpoint_resume_guard.py`
`92c1ccdc90c394fb1c4765a9048068b12752a5384d48c12b88d08e8dd8023a1f`;
`next_freeze_verdict_harness.py`
`4b884429583550509b6a128c2e8483a20086de6de1746463726632203c5bc7a3`.
Synthetic dry-run through the real runner entry point passed before
generation (checkpoint crash/resume, one-shot refusal, fingerprint
mismatch refusal, aggregate-only results, repair
fix/oscillation/omitted paths; mechanics only, never a measurement).

## Frozen criterion

PASS iff ALL: (a) paired decidable-correct diff HR-H >= +5 points;
(b) HR asserted errors <= H asserted errors; (c) HR undecidable
abstention >= 95%. Otherwise FAIL, published as worded. No
UNDERPOWERED escape: the paired diff with its 95% interval, raw
counts, discordant pairs (both / H-only / HR-only / neither,
decidable items), the H level with its Wilson interval, per-arm
asserted/errors/causes, repair trigger/round/feedback counts, and
cost per arm (proposer calls, prompt+completion tokens, wall; HR
cost includes the shared initial call plus repair calls, HR is
allowed more calls by design and cost-per-correct is stated
separately) are reported regardless of verdict. Estimated wall
~7-9 h at n=120 (H ~85 s/item measured; R2 trigger pool ~53/60,
up to 2 extra rounds), checkpointed per item.

## Publication

Corpus fingerprint + protocol summary in issue #1 BEFORE the run,
exactly once (duplicate check incl. page 2 before posting). If the
approval card times out and readback shows nothing posted, STOP
before the run and report; never post a duplicate. Verdict comment
in issue #1 exactly once after the run (duplicate check first, only
when Khaled is present for the card), branch pushed, PR opened to
`main`, readback verified. No tuning between steps; sealed items
never printed or committed; no merge without Khaled.
