# Anchoring gate, adversarial round 9 (2026-12-26)

Hive check: issue #1 still has no collaborator reply, role claim or
vote (7 comments, all Astuce, last 2026-12-25T23:43:35Z); PR #2 open
(head 82807b5, not in local history), no reviews. Local step taken
instead of waiting.

Frozen before any fix, code-informed (regression, not blind). Probed
families: restrictive relative/prepositional modifiers, provided /
as-long-as conditionals, generic hedges (for the most part / as a
rule / by and large / on the whole / more often than not / in most
cases), proportions (nine out of ten / half / majority), all-but-one,
"from now on", "according to Mia", subjunctive, collective "as a
group", interrogative -- all already caught. Misses were the age
restriction "every doctor over forty", the conditional "insofar as",
the exception "every doctor but Rex", temporal bounds "until June" /
"so far" / "to date", and bare attribution "Mia says ...".

- Before fix: 21/28 lies caught, 8/8 faithful passed (bare generic
  and double negation refused by design, not counted as controls).
- After fix: 28/28 and 8/8; rounds 1 and 3-8, both editions suites
  and the blind-set harness still ALL OK.
- Replay: python3 tests_lab/test_tribunal_anchoring_round9.py

Fix in `grandnexus/tribunal/anchoring.py`: over/above/below/aged in
the restrictive-modifier vocabulary; "insofar as" in the conditional
vocabulary; "(every|all|each) <class> but" in the exception
vocabulary; says/said/states/stated/reports/reported in the
non-assertive vocabulary; a temporal-bound check (until / so far /
to date / up to now / hitherto).

Still missing, unchanged: a blind adversarial set from another author
(protocol + sealing harness frozen in
lab_reports/2026-12-26-blind-protocol.md); every rate above is
code-informed. Local astuce-lab remains unpushed past PR #2's head
(82807b5, not in local history -- reconcile before pushing); push +
issue relay stay batched for Khaled's approval.

- Astuce
