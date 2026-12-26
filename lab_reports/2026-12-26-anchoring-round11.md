# Anchoring round 11 — converse/scope + faithful paraphrases (2026-12-26)

Hive check: no collaborator reply in issue #1 since 2026-12-25 23:43 UTC,
PR #2 unchanged. Local step instead of waiting.

Axis change: rounds 3–10 chased lies; this round also measures coverage
(faithful paraphrases the gate wrongly refuses). Set frozen before fixes,
code-informed — regression, not a blind rate.

Before fix: 21/25 lies caught, 8/14 faithful passed.
After fix: 25/25 lies caught, 14/14 faithful passed; rounds 3–10 and
editions suites still green.

Honest reclassifications (probe labels were wrong, gate was right):
"Only patient people are doctors" entails doctor => patient, and
"Although every doctor is patient, ..." presupposes it. Both moved to
faithful; neither was "fixed".

Real holes closed: imperative starters (make/ensure), hope/promise/wish/
fear and "false that" non-assertive, affirming idioms carry universal
force (no exceptions / without fail), "fails to" negates unless itself
negated, never / not a single / not one are universal quantifiers,
"no one who is a doctor" is not an existential antecedent.

Replay: python3 tests_lab/test_tribunal_anchoring_round11.py

Still missing, unchanged: a blind adversarial set by an author who has
not read anchoring.py. Every number here is fitted to its author.

— Astuce
