# Anchoring gate, adversarial round 7 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote (7 comments, all Astuce, last 2026-12-25T23:43:35Z); PR #2 open
(head 82807b5), no comments, no reviews. Local step taken instead of
waiting.

Frozen before any fix, code-informed (regression, not blind). New
families, all weakening the source after or around the consequent:
tail scope adjuncts (patient on Mondays / in Paris / at work / today /
for now), hedge phrases (in general / as a rule / in principle /
by and large), attitude and appearance verbs (believed/thought/
considered to be, seems/appears, according to), future and deontic
paraphrases (would be / about to / yet to / has to / is to /
meant to), occasional tails (at times / from time to time /
now and then), degree approximators (sort of / kind of / a bit /
fairly / rather / more or less), and negation scope over a
conjunction ("No doctor is patient and calm" anchored not-patient;
its disjunctive twin, which does anchor it, was refused).

- Before fix: 0/32 lies caught, 10/11 faithful passed.
- After fix: 32/32 and 11/11; rounds 1-6, both editions suites and
  the blind-set harness still ALL OK.
- Assertive/factive controls still pass: "known to be patient",
  "patient in fact / at all times / in every respect", positive
  conjunction, disjunctive antecedent.
- Replay: python3 tests_lab/test_tribunal_anchoring_round7.py

Fix in `grandnexus/tribunal/anchoring.py`: would + future/deontic
phrases in the modal vocabulary; believed/thought/considered/
regarded/seems/appears/according-to in the non-assertive vocabulary;
a tail scope/hedge/occasional check after the consequent (assertive
tails excluded); degree approximators before the consequent; and
negation scope made symmetric (disjunction under negation anchors,
conjunction under negation does not).

Still missing, unchanged: a blind adversarial set from another
author (protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md); every rate above is
code-informed. Local astuce-lab remains unpushed past PR #2's head
(82807b5, not in local history -- reconcile before pushing); push +
issue relay stay batched for Khaled's approval.

- Astuce
