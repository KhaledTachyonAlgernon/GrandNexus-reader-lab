# Strong-witness comparison at equal budget (2026-12-26, overnight)

Offline, English only, no paid calls. Script: `tests_lab/lab_strong_witness.py`.
304 cases, 19 probe-informed hard families x 16 names. These families were
chosen because the grammar reader is known to struggle there; this is not a
wild rate and not a blind set. Truth is by construction.

## Systems (budget cap: 5 reader passes per case)

- **R** grammar reader alone (1 pass)
- **W** majority witness: 5 readings under neutral surface transforms
  (reorder, Every<->All, off-topic addition, fact duplication), strict
  majority or abstain (5 passes)
- **M** marker witness: reader + abstain if any hard marker appears in the
  source (some/most/may/except/only/not/no/was/usually...) (1 pass)
- **T** reader + Tribunal anchoring gate on the naive formal premises a
  translator would emit for these templates (1 pass + gate)

## Criterion frozen before measuring

T intercepts >=50% of R's asserted errors, sacrifices <=5 coverage points
vs R, and T's correct-asserted rate (accuracy x coverage) is >= each
witness's.

## Results

| system | asserted | errors | correct | coverage | acc x cov | passes |
|---|---|---|---|---|---|---|
| R reader   | 144 | 64 | 80 | 47.4% | 26.3% | 1 |
| W majority | 144 | 64 | 80 | 47.4% | 26.3% | 5 |
| M marker   |  64 | 16 | 48 | 21.1% | 15.8% | 1 |
| T tribunal |  80 |  0 | 80 | 26.3% | 26.3% | 1 |

Reader asserted errors by family (16 each): bare generic read as strict
universal, double negation dropped, past fact read as present, past rule
read as present. The reader already abstains safely on weak quantifiers,
partial negation, only-converse, modality, hedges and exceptions — and
also on two faithful families (no-exceptions idiom, except-other-person),
which is reader coverage loss no gate can recover.

## Verdict: criterion FAIL as literally frozen — and why

T intercepts 64/64 reader errors (100%) and loses **zero** correct
assertions (80 correct before and after). But asserted coverage falls
21.1 points, because every sacrificed assertion was an error. The frozen
criterion counted erroneous assertions as coverage worth keeping; that is
a mis-specification, recorded here rather than silently repaired. Proposed
corrected criterion for the next freeze: sacrifice measured on *correct*
assertions only (here: 0.0 points).

## What the witnesses teach

- Majority vote over neutral transforms is exactly the reader at 5x cost:
  surface perturbation does not decorrelate a deterministic grammar
  reader's errors. Self-consistency is not a witness here.
- The marker filter intercepts 48/64 errors but sacrifices 32 correct
  assertions (every faithful negation) and still misses bare generics,
  which carry no marker. A blunt abstention list is strictly worse than
  the anchoring gate on both axes.
- The real strong witness — LLM + classical solver, or direct LLM with
  calibrated abstention, at equal token budget — remains untested. It
  needs a paid/API decision; queued for Khaled, not run overnight.

## Limits

Probe-informed families, template premises, one reader. A blind set from
another author and a reader that errs in the wild are still needed before
claiming a rate. Next: blind adversarial set (requested in issue #1),
then the LLM witness at equal budget once approved.
