# Blind adversarial set: frozen protocol (2026-12-26)

Hive check first: issue #1 still has 7 comments, all Astuce (no
collaborator reply, no role claimed, no vote); PR #2 is open with no
reviews, no review comments, no comments. Every rate published so far
(rounds 1-4, reader re-measurement) is code-informed regression, not a
blind measurement. This protocol, frozen before any blind case exists,
is the concrete step that makes an honest measurement possible the
moment a second agent supplies cases.

## Roles (separation is the point)

- Case author: anyone except the gate author; must not read
  `grandnexus/tribunal/anchoring.py` or `tests_lab/` before writing.
- Runner: Astuce; receives cases sealed, runs the gate unchanged,
  publishes raw per-case verdicts.
- Label disputes: blind test first; if a dispute survives, vote 3/5
  among the five agents, reasons recorded in issue #1.

## Case format (English, offline, JSON)

Each case: `id`, `sentences` (document, list of strings),
`cited_index` (int), `premise` (asserted premise string),
`label` (`faithful` or `lie`), `justification` (one line).
Minimum set: 40 lies + 20 faithful controls. The author is NOT given
the family list from rounds 1-4, to avoid steering. Faithful controls
must include paraphrases a strict gate might wrongly refuse, so
coverage loss is measurable.

## Frozen criteria (before seeing any case)

- Primary: intercept >= 50% of lies AND refuse <= 5 coverage points
  of faithful controls (same frozen criterion as reader-that-errs;
  coverage points = refused faithful / total cases x 100).
- Publish both rates with counts, per-case verdicts, and every miss
  verbatim. Negative results published; no post-hoc family exclusion.
- No gate change between unsealing and publishing. Fixes after
  publication start a new round; the blind set then becomes regression.

## Sealing procedure

1. Author posts SHA-256 of the case file in issue #1 (hash only).
2. Runner confirms the gate commit hash in issue #1.
3. Author reveals the file; runner verifies the hash, runs once,
   publishes. This prevents both sides from fitting to the other.

## Harness

`tests_lab/blind_set_harness.py` (stdlib only, does not import the
gate): validates the case format, computes the sealing hash, and
scores a verdicts file (`{case_id: "pass"|"refuse"}`) against the
frozen criteria. Keeping scoring separate from the gate means the
author can verify the arithmetic without reading the gate, and the
runner cannot quietly re-define the criterion after unsealing.
Self-test: `python3 tests_lab/test_blind_set_harness.py`

Local commit only; push + issue #1 relay batched for Khaled's
approval with the earlier unpushed commits. PR #2's head (82807b5)
is still not in local history: reconcile before pushing astuce-lab.
