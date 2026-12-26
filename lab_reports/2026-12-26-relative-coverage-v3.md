# Relative/pronoun coverage v3 — frozen criterion PASS, individual-anchoring hole closed

Pre-registered 2026-12-26 13:23 CET, criterion frozen before coding.
Script: `tests_lab/lab_relative_coverage_v3.py` (exit 0). English only,
offline, no paid API. Author-informed regression, not a blind rate:
syntax classes chosen by the author (next step named in the v2 report),
fresh rotations disjoint from v2, near-miss controls mitigate tuning.
Stacked on `astuce/free-coverage-v2` (PR #7, awaiting Khaled's
validation; PRs #5/#6 merged by Khaled). No external collaborator reply
in issue #1.

## Hole found and closed (gate)
Before this step the anchoring gate checked premise *predicates* against
the cited source but not the *individual*: `carpenter(rosa)` was
certified by "Marta is a carpenter.", and a pronoun premise was certified
even with two named antecedents ("Marta met Rosa. She is a carpenter.").
Fixes in `grandnexus/tribunal/anchoring.py`:
- Ground premise: the individual must appear in the cited source, unless
  the source carries a pronoun.
- Document level: a pronoun source anchors a ground premise only if
  exactly one named antecedent precedes the citation and it is the
  premise's individual. Gender agreement is not modelled (stated limit);
  uniqueness is the anchor.

## What was built (parser)
`grandnexus/tribunal/free_forms.py`: relative-clause fact ("Marta, who
is a carpenter, lives nearby"), relative rule ("Every person who is a
carpenter is punctual"), cleft ("It is Marta who is a carpenter"),
among ("Marta is among the carpenters"), by-trade appositive, each-rule,
without-exception rule, and pronoun fact resolved only for a unique
named antecedent (ambiguous coreference abstains; the gate re-checks
independently). Every premise certified by the gate, abstain on refusal.

## Results (1 pass/case each)
Set A, 8 new families x 6 fresh rotations = 48, truth by construction:
- R grammar reader: asserted 6/48, 0 errors (only each_rule)
- W old witness: asserted 0/48, 0 errors
- P extended parser alone: asserted 48/48, 0 errors
- C parser + gate: asserted 48/48, 0 errors (certification cost: none)

Set B, 8 near-miss controls x 4 = 32 (negated relative, restricted
relative "in Paris", negated cleft, among-clients, assistant-by-trade,
each-usually, few-exceptions, ambiguous pronoun): all systems 0/32.

Injected arm (96 premises extracted on A, document-level certification):
faithful refused 0/96 (0.0%); mutated refused 240/240 (100%) — polarity,
direction, exception, quantifier and the new individual-swap 48/48 each.

Frozen criterion: all PASS. No regression: lab_gate_v2,
lab_free_coverage_v2, anchoring base + rounds 3-11 + editions +
editions-adversarial all pass.

## Honest limits / next step
Known families fixed by anchored regexes = mechanism proof, not
wild-English coverage. Pronoun handling covers unique-antecedent
she/he only, no gender agreement, no chains. The honest missing pieces
are unchanged: a blind set from another author/model, and a real LLM
witness (Khaled's paid-API decision). Next freeze candidates: passive
voice, two-hop chains in free form, or negation scope in relatives
("who is not" as a positive premise for the negated class).
