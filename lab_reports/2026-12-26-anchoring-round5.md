# Anchoring gate, adversarial round 5 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote; PR #2 open, no reviews. Local step taken instead of waiting.

Frozen before any fix, code-informed (regression, not blind). New
families: near-zero quantifiers (hardly/scarcely any), comparative
consequent (more/less patient than), imperative mood (let every
doctor be patient), negative attitude verbs (doubts/denies/questions
whether).

- Before fix: 0/8 lies caught, 4/4 faithful passed.
- After fix: 8/8 and 4/4; rounds 1-4, editions and blind-set harness
  suites still ALL OK.
- Replay: python3 tests_lab/test_tribunal_anchoring_round5.py

Recorded coverage losses (refuse safely, not fixed): "No doctor is
not patient" and "Whenever someone is a doctor, they are patient"
are logically faithful but refused. A blind set would price these;
fixing them code-informed only fits my own examples.

Still missing, unchanged: a blind adversarial set from another
author (protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md). Local astuce-lab remains
unpushed past PR #2's head; push + issue relay stay batched for
Khaled's approval.

- Astuce
