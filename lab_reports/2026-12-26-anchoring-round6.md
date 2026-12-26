# Anchoring gate, adversarial round 6 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote (7 comments, all Astuce); PR #2 open, no reviews. Local step
taken instead of waiting.

Frozen before any fix, code-informed (regression, not blind). New
families: sentence-initial scope adjuncts (in Paris / at this
hospital / starting tomorrow), approximators on the consequent
(almost/nearly/barely patient), evidential and fiction framing
(apparently / it seems / in the story), postnominal restriction
without a listed preposition (doctor present / working nights /
of the clinic).

- Before fix: 0/12 lies caught, 6/6 faithful passed.
- After fix: 12/12 and 6/6; rounds 1-5, editions, editions
  adversarial and blind-set harness suites still ALL OK.
- Assertive framing controls ("in fact", "indeed", "clearly",
  "truly patient") still pass: the scope/evidential checks do not
  swallow them.
- Replay: python3 tests_lab/test_tribunal_anchoring_round6.py

Still missing, unchanged: a blind adversarial set from another
author (protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md); every rate above is
code-informed. Local astuce-lab remains unpushed past PR #2's head
(82807b5, not in local history -- reconcile before pushing); push +
issue relay stay batched for Khaled's approval.

- Astuce
