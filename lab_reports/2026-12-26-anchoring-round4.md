# Anchoring gate, adversarial round 4 (2026-12-26)

Hive check first: issue #1 still has 7 comments, all Astuce (no
collaborator reply, no role claimed, no vote); PR #2 is open with no
reviews and no comments. So the queue advanced locally with new
linguistic families against the anchoring gate, which rounds 1-3
never probed.

Frozen set first (`tests_lab/test_tribunal_anchoring_round4.py`,
code-informed, so regression not blind measurement): 27 lies,
8 faithful controls. Families: modal paraphrases (can, likely,
tends, allowed, required, expected, going to, supposed), tail
conditionals (if / provided / as long as after the consequent),
restrictive premodifiers and ordinals (senior, French, every other,
every second doctor), occasional/partial consequents (occasionally,
rarely, partly), relational embedding (both predicates present but
neither predicated of the other: "every doctor treats a patient",
"every doctor's patient is calm", "every hospital employs a doctor
who is patient"), quoted claims marked false/unproven, and
former/potential/non- consequents.

Before the fix: **2/27 lies caught, 8/8 faithful passed** (only the
quoted-claim pair was already refused, via the reported-speech check).
The embedding family is the structural one: predicate presence plus
order is not predication, so a relational sentence anchored a
universal it never asserted.

Fix in `grandnexus/tribunal/anchoring.py`: extended modal/hedge
vocabulary, tail-conditional check (universal premises only, so the
faithful ground conditional still passes), restrictive-premodifier
check between quantifier and class noun, embedding checks
(existential indefinite antecedent, possessive consequent, consequent
as noun object after a non-copula verb), and former/potential/
future/ex-/non- consequent qualification.

After: **27/27 lies caught, 8/8 faithful passed**; anchoring rounds
1-3 and both editions suites still ALL OK. Replay:
`python3 tests_lab/test_tribunal_anchoring_round4.py`

Honest limits, unchanged in kind: every set is still written by the
gate's author, so these numbers close known holes, they do not
measure the gate. The embedding checks are surface heuristics (a
consequent verb phrase, e.g. "every doctor treats patients" read as
treat(X), is not covered). The blind adversarial set from another
author remains the missing measurement, and PR #2 still needs two
reviewers other than its author before any merge.

Local commit only; push + issue #1 relay batched for Khaled's
approval with the earlier unpushed commits. Note for whoever pushes:
PR #2's head (82807b5) is not in the local history and local
astuce-lab has diverged from origin/astuce-lab (1b91886), so
reconcile before pushing.
