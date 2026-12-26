# Anchoring gate, adversarial round 10 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote (7 comments, all Astuce, last 2026-12-25T23:43:35Z); PR #2 open
(head 82807b5, not in local history), no reviews. Local step taken
instead of waiting.

Frozen before any fix, code-informed (regression, not blind). Probed
families: unless, frequency adverbs, at-least/at-most, minority,
used-to/will/would/should/must/ought, suppose, as-if, even-if,
locative/present/with-licence restrictions, not-all, no-longer,
not-yet, formerly, tends-to, likely/probably/perhaps, seems/appears,
allegedly/reportedly, generic hedges, almost/nearly/virtually/
practically-all, except-when, save-for, other-than -- all already
caught. Misses were hypothetical framing ("imagine", "picture"),
embedded question ("whether"), bare quotation, hearsay ("rumour has
it", "word is"), attribution by writing ("Mia wrote"), "to Mia's
mind", and exception synonyms ("aside from Rex", "Rex aside",
"Rex excepted", "bar Rex", "besides Rex"). One false refusal:
"bar none" read as negative. "Whoever is a doctor is patient" is
refused by design (unknown quantifier form), not counted.

- Before fix: 4/22 lies caught, 6/7 faithful passed.
- After fix: 22/22 and 7/7; rounds 1 and 3-9, both editions suites
  and the blind-set harness still ALL OK.
- Replay: python3 tests_lab/test_tribunal_anchoring_round10.py

Fix in `grandnexus/tribunal/anchoring.py`: imagine/picture/whether/
rumour/word-is/wrote/to-X's-mind in the non-assertive vocabulary, a
bare-quotation check, aside-from/bar/besides/aside/excepted in the
exception vocabulary, and "bar none" stripped as an affirming idiom
(sentence-initial "Besides," = moreover stays faithful).

Still missing, unchanged: a blind adversarial set from another author
(protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md); every rate above is
code-informed. Local astuce-lab remains unpushed past PR #2's head
(82807b5, not in local history -- reconcile before pushing); push +
issue relay stay batched for Khaled's approval.

- Astuce
