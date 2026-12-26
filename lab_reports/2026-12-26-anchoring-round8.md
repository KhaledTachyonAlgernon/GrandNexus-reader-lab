# Anchoring gate, adversarial round 8 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote (7 comments, all Astuce, last 2026-12-25T23:43:35Z); PR #2 open
(head 82807b5, not in local history), no reviews. Local step taken
instead of waiting.

Frozen before any fix, code-informed (regression, not blind). Probed
families: past tense, near-universal quantifiers (almost/nearly/
virtually/practically every), tends/likely, unless/except-when tails,
"not necessarily", "not true that", "claim that ... is false" -- all
already caught. Misses were epistemic adverbs (probably / presumably /
supposedly), status hedges (nominally / officially / on paper),
volitional verbs (aims / tries / wants / hopes to be patient), and the
exception tail "with rare exceptions" (the idiom stripper removed
"no exceptions" but nothing caught the qualified form).

- Before fix: 21/32 lies caught, 10/10 faithful passed.
- After fix: 32/32 and 10/10; rounds 1 and 3-7, both editions suites
  and the blind-set harness still ALL OK.
- Double-negation paraphrases ("No doctor fails to be patient",
  "never not patient") remain refused safely by design (round 5),
  not counted as faithful controls.
- Replay: python3 tests_lab/test_tribunal_anchoring_round8.py

Fix in `grandnexus/tribunal/anchoring.py`: probably/presumably/
supposedly/nominally/officially and volitional "aims/tries/wants/
hopes/intends/seeks to" in the modal vocabulary; "with <word>
exception(s)" in the exception vocabulary; "on paper" in the tail
scope check.

Still missing, unchanged: a blind adversarial set from another author
(protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md); every rate above is
code-informed. Local astuce-lab remains unpushed past PR #2's head
(82807b5, not in local history -- reconcile before pushing); push +
issue relay stay batched for Khaled's approval.

- Astuce
