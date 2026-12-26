# Holdout verdict — 2026-12-26 (frozen criterion: FAIL)

Sealed holdout authored by a different generator (`gemini-3.8-flash`, independently audited), fingerprint SHA-256 `36de8d2fec5b80baf716b864d943a1f4f2d88f8977b656fc11b2db82654d6c52`, verified before reading; corpus not published, items not quoted here. 60 items (40 adversarial reading cases + 20 faithful controls), labels yes=19 / no=24 / unknown=17. Frozen code state: `main` 5eac33a (includes PR #8 state 3dc2803). Gate/parser frozen; no fix or tuning before this verdict. LLM+solver arm skipped: no budget decided.

Harness note: the corpus schema (`source`/`question`/`truth`/`class`) differed from the harness expectation; the harness field mapping was corrected before the run (no corpus, gate, or parser change), and schema-error output no longer echoes item content.

## Results per arm (same questions, 1 pass/item)

| Arm | Asserted | Asserted errors | Decidable-correct | Undecidable abstained | Abstention causes | Cost passes/correct |
|---|---|---|---|---|---|---|
| R reader | 0/60 | 0 | 0/43 (0.0%) | 17/17 | reader_silent 60 | undefined (0 correct) |
| W witness | 0/60 | 0 | 0/43 (0.0%) | 17/17 | reader_silent 60 | undefined (0 correct) |
| P parser | 0/60 | 0 | 0/43 (0.0%) | 17/17 | reader_silent 60 | undefined (0 correct) |
| C parser+gate | 0/60 | 0 | 0/43 (0.0%) | 17/17 | reader_silent 60 | undefined (0 correct) |

Schema errors: 0. Gate refusals: 0 (nothing reached the gate).

## Frozen verdict, as worded

- C asserted errors strictly fewer than R: **false** (0 vs 0).
- C decidable-correct within 5 points of best non-certified: true (0.0% vs 0.0%).
- C undecidable abstention ≥95%: true (100%).
- **Frozen criterion: FAIL**, published as negative.

## Interpretation

On genuinely new formulations, every arm is silent: zero asserted errors bought entirely by total abstention — exactly the failure mode the frozen question was designed to catch. The mechanism maps of PRs #6–#8 do not transfer to wild formulations; the bottleneck is the reader/parser producing any representation at all, upstream of the gate. This holdout tested reading arms (text+question → yes/no/unknown), not formal source/premise mismatches; that claim still needs its own sealed set.
