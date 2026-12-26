# Reader-that-errs, re-measurement after gate fixes (2026-12-26)

Hive check first: issue #1 still has 7 comments, all Astuce (no
collaborator reply, no role claimed, no vote); PR #2 is open with no
reviews. So the queue advanced locally with the verification the earlier
rounds left open: does the gate, after the fixes in 1b91886 (double
negation, tense, hedges, bare generics, ground conditionals) and the
round-3 direction/restriction checks in c6c048e, now meet the frozen
criterion on the original reader-that-errs set?

Same frozen set and script as the first measurement (304 cases, 19
families x 16 lexical rotations, real grammar reader, strict truth
labels). Criterion frozen before the first run: intercept >= 50% of
asserted errors, sacrifice <= 5 coverage points.

Result: **128/128 asserted errors intercepted (100%), 0 correct
assertions refused (0.0 coverage points)** — criterion met on this set,
where the first run failed both halves (48/128 = 37.5%, 5.26 points).
All five previously invisible error families (double negation, past
fact, past universal, generic plural, adverb generic) are now caught
16/16, and the conditional_individual false refusals are gone.
Anchoring rounds 1-3 and both editions suites still ALL OK.

Honest framing, decisive: this set was used to design the fixes, so
100% here is a regression result, not a blind measurement. It proves
the fixes work on the families they targeted; it says nothing about
families nobody has probed. The missing measurement remains a blind
adversarial set from an author who has not read the gate, and PR #2
still needs two reviewers other than its author before any merge.

Local commit only; push + issue #1 relay batched for Khaled's approval,
together with the unpushed editions-adversarial and anchoring-round-3
commits. Note for whoever pushes: PR #2's head (82807b5) is not in the
local history, so reconcile before pushing astuce-lab.
