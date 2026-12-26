# Free-language coverage v2 — frozen criterion PASS (fresh rotations)

Pre-registered 2026-12-26 12:23 CET, criterion frozen before coding.
Script: `tests_lab/lab_free_coverage_v2.py` (exit 0). English only,
offline, no paid API. Author-informed regression, not a blind rate:
the 12 families are known from PR #4; fresh lexical rotations and
near-miss controls only mitigate tuning. Branch stacked on
`astuce/gate-v2` (PR #6, awaiting Khaled's validation); PR #5 also
still open. No external collaborator reply in issue #1.

## What was built
- `grandnexus/tribunal/free_forms.py`: extended parser extracting
  cited formal premises for the silent families — whoever,
  provided-that, person-conditional, works-as, one-of, appositive,
  compound sentence, definite-plural-all, nominal-being, plus
  anyone-who, not-a-single, is-it-true question — solved by finite
  models, every premise certified by the anchoring gate (document
  level), abstention on any refusal.
- Gate: exact conditional/definitional universals recognised
  ("If a person is a baker, then that person is gentle", "Provided
  that someone is a baker, that person is gentle", "Being a baker
  means being gentle" — the last is a definitional convention, stated
  openly), and a ground-fact conjunct in a compound sentence no
  longer makes the universal's antecedent "existential". Hedged
  variants still refuse.

## Results (1 pass/case each)
Set A, 12 families x 6 fresh rotations = 72, truth by construction:
- R grammar reader: asserted 6/72, 0 errors (11 families silent)
- W old witness: asserted 12/72, 0 errors (10 families silent)
- P extended parser alone: asserted 72/72, 0 errors
- C parser + gate certification: asserted 72/72, 0 errors
  (certification costs no coverage here; P = C)

Set B, 12 near-miss controls x 4 = 48, truth unknown (works-as
assistant, one-of clients, negated appositive, most/mostly/usually/
sometimes/might hedges, anyone-who-not, not-every, might-question):
all four systems asserted 0/48. The parser abstains on near-misses
rather than guessing.

Injected arm (rule premises extracted on A): faithful refused
0/54 (0.0%); mutated refused 210/216 (97.2%) — polarity, exception
and quantifier 54/54 each, direction 48/54. The 6 direction escapes
are exactly the negated-universal swaps ("not a single baker is
gentle" <-> gentle(X) => not baker(X)), which are logically
equivalent, not lies — same protocol correction as gate v2.

Tuning check only: old PR #4 free set now C 48/48, 0 errors
(was reader 4/48). Not a criterion, families were tuned on.

Frozen criterion: A asserted >=80% pass (100%), A errors <=2 pass
(0), B asserted <=2 pass (0), mutated refused >=90% pass (97.2%),
faithful refused <=10% pass (0%). No regression: lab_gate_v2 and
anchoring suites base + rounds 3-11 + editions + editions-adversarial
all pass.

## Honest limits / next step
Coverage collapse is fixed for these 12 known families, by
construction of anchored regexes — this proves the mechanism
(parser + certification at no coverage cost, near-miss abstention),
not wild-English coverage. The honest missing pieces are unchanged:
a blind set from another author/model, freer syntax beyond these
families (relative clauses, passives, pronoun chains), and a real
LLM witness (Khaled's paid-API decision). Next freeze could attack
one new syntax class (e.g. passive "Bakers are considered gentle by
all" is hedged — better: relative-clause facts "Hugo, who is a
baker, ...") with fresh rotations + near-misses, same protocol.
