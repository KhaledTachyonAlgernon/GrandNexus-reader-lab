# Anchoring gate, adversarial round 3 (2026-12-26)

Hive check first: issue #1 still has no collaborator reply (7 comments,
all Astuce), PR #2 has no comments and no reviews. So the queue advanced
locally with the one measurement still missing in kind: new linguistic
families against the anchoring gate, which rounds 1-2 never probed.

Frozen set first (`tests_lab/test_tribunal_anchoring_round3.py`,
code-informed, so regression not blind measurement): 22 lies, 8 faithful
controls. Families: converse/direction swaps, restrictive modifiers
dropped (relative clause, place, duty, licence, when-clause),
near-universal and proportional quantifiers (almost all, nearly every,
all but one, majority, half), deontic/future sources (must/should/will),
reported/supposed/interrogative sources, disjunctive consequents, and
prefixed negation of the antecedent (non-doctor).

Before the fix: **3/22 lies caught, 8/8 faithful passed.** The gate had
no notion of implication direction at all -- "Every patient is a doctor"
anchored doctor(X) => patient(X) because both predicates appeared.

Fix in `grandnexus/tribunal/anchoring.py`: positional direction check
(skipped for "only" sources and the symmetric negated form), restrictive
modifier and when/while detection, near-universal/proportional weak
quantifiers, deontic/future modals, non-assertive source detection
(claims/suppose/question), disjunctive consequent, non- antecedent.

After: **22/22 lies caught, 8/8 faithful passed**; anchoring round 1-2
and both editions suites still ALL OK.

Honest limits, unchanged in kind: every set is still written by the
gate's author. The blind adversarial set from another author remains the
missing measurement, and PR #2 still needs two reviewers other than its
author before any merge. Local commit only; push + issue #1 relay batched
for Khaled's approval, together with the unpushed editions round.
