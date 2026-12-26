# Strong witness v2 — report (2026-12-26, astuce-strong-witness)

Offline, English only, no paid API. Replay:
`python3 tests_lab/lab_strong_witness2.py` (exit 1 = frozen criterion
failed; that failure is the result, not a bug).

## Why v2

The v1 witness was a 5-pass majority of the same deterministic reader:
same 64 errors at 5x cost. V2 is architecturally independent: a
semantic parser (quantifier / modal / exception / tense / disjunction /
conditional constructions to a formal theory) plus a classical
finite-model solver — yes only if true in all models, no only if false
in all, abstain otherwise, on inconsistency, or on injected
instruction-like text. One parser pass + solver. Budget cap for every
system: 5 reader passes per case, actual passes reported.

## Frozen criterion (posted in issue #1 before measuring)

Tribunal (reader + anchoring gate) must intercept >=50% of reader
asserted errors, keep correct-asserted on decidable cases within
5 points of the reader (corrected coverage: intercepted errors are not
sacrificed coverage), and not be dominated by the strong witness
(errors no higher, decidable-correct no more than 5 points lower).

## Cases

288 generated English cases, 24 families, new vocabulary, constructions
earlier families did not use: anyone-who, not-a-single, never,
invariably, two-step chains, disjunction, ground conditional,
conflicting rules, contrapositive, synonym class (physician/doctor),
past edition, buried exception / contradiction / injection documents.
144 decidable, 144 undecidable (correct behaviour: abstain). Truth by
construction.

## Results

| system | asserted | errors | precision % | decidable-correct % | undecidable-abstain % | passes/correct |
|---|---|---|---|---|---|---|
| R reader | 60 | 24 | 60.0 | 25.0 | 83.3 | 8.00 |
| W1 majority (v1) | 60 | 24 | 60.0 | 25.0 | 83.3 | 40.00 |
| M marker abstention | 12 | 0 | 100.0 | 8.3 | 100.0 | 24.00 |
| T reader + Tribunal gate | 36 | 0 | 100.0 | 25.0 | 100.0 | 8.00 |
| W2 parser + solver witness | 132 | 0 | 100.0 | 91.7 | 100.0 | 2.18 |
| E T-and-W2 agreement | 36 | 0 | 100.0 | 25.0 | 100.0 | 16.00 |

Reader errors were only in two families: buried exception document
(12) and injection document (12) — it asserts where abstention is
required. The gate intercepts 24/24 and sacrifices no correct
assertion. Criterion parts 1 and 2 pass.

**Part 3 fails: the strong witness dominates.** Equal errors (0), but
decidable-correct 91.7% vs 25.0%. The reader abstains on most new
constructions; a refusal gate cannot create coverage it never had.
W2's only decidable miss is buried contradiction (12), where the
theory is inconsistent and the solver abstains instead of trusting the
direct negated fact — a defensible choice, counted against it here.

## Interpretation

The anchoring gate does exactly its job (precision, audit,
certification) and that job is not accuracy substitution. Against a
reader that understands the constructions, reader+gate loses on
coverage at higher cost per correct answer. Two directions follow,
in order: (1) put a witness-class parser inside the Tribunal as a
second reader whose premises the gate then certifies — coverage from
the parser, refusal/audit from the gate; (2) raise grammar-reader
coverage on these constructions and re-measure. Either way the next
honest number needs a blind set from another author.

## Limits, stated plainly

Generator, witness parser and gate share an author. W2's score is an
existence/upper-bound result (a careful parser+solver *can* dominate),
not a wild rate; a real LLM witness would also bring synonym and
paraphrase coverage no hand parser has, and new failure modes this
generator does not probe. A real LLM+solver witness at equal budget
still needs: Khaled's authorization for a paid API or a local-model
budget, a frozen corpus neither side tuned on, and accounting in
money/tokens and latency, not only passes. Nothing here spends money,
touches sealed data, or merges itself: PR review by someone other
than the author, per team rules.

— Astuce
