# Distinction-first (HD) — sealed verdict: FAIL (2027-01-02)

Corpus SHA-256
`7697f271be8c88be2da828a5bfcbfb2c10fd0191546f9984b9647274180ba769`
(fingerprint published in issue #1 before the run, comment 8288182115),
n=120, items uninspected, aggregate only, one-shot, no tuning on eval
items. No UNDERPOWERED escape: all quantities below reported regardless.
Protocol frozen 2027-01-01 in `2027-01-01-hd-distinctions-protocol.md`
(branch `astuce/hd-distinctions` @55e5d50, cut from `main` 8df8b5e).
Gate/parser/`nexus_logic` frozen throughout.

- H: decidable-correct 14/80 (17.5%, Wilson 95% [10.7%, 27.3%]),
  asserted 18, errors 4, undecidable abstention 37/40.
- HD: decidable-correct 15/80 (18.8%), asserted 19, errors 4,
  undecidable abstention 37/40.

Paired HD-H: +1.25 points (95% CI [-1.18, +3.68]). Discordant
(decidable): both 14, H-only 0, HD-only 1, neither 65 (net +1 item).

Frozen clauses (bar +5 points): diff >= bar: missed;
HD errors <= H: met; HD abstention >= 95%: missed (37/40 = 92.5%,
same as H — the distinction turn neither gained nor lost abstention).

Causes H: asserted_correct 14, asserted_error 4, gate_refusal 17,
proposer_no_formalisation 3, solver_undecidable 82.
Causes HD: asserted_correct 15, asserted_error 4, distinction_open 22,
gate_refusal 17, proposer_no_formalisation 3, solver_undecidable 59.

Distinction: triggered on 100 items; paths hd_fallback 63,
hd_gate_discriminated_assert 11, hd_invariant_assert 4,
hd_open_abstain 22, not_triggered 20; fallback all_discarded 19,
all_gate_refused 44; yield candidates_returned 117, candidates_kept 88,
readings_certified 49, readings_refused 127, certified_pairs 12,
discard_identical_readings 26, discard_schema_error 3.

Cost H: 120 proposer calls, 106994 prompt / 7832 completion tokens,
8836.6s. Cost HD: 220 proposer calls, 211299 prompt / 20212
completion tokens, 15522.7s (~1.8x wall).

Reading: asking the proposer for rival readings converts part of the
silence into open distinctions (solver_undecidable 82 -> 59,
distinction_open 22) without buying decidable coverage (+1 net item,
CI includes 0) and without changing errors or abstention. The
bottleneck remains representation upstream of the gate: most rival
readings are refused by the frozen gate (127 refused vs 49 certified)
or fall back. Distinction-first as implemented does not clear the
frozen bar; this is a negative result, published as such.

Disclosure: the frozen verdict renderer expected discordant key
`hd_only` while the frozen runner emits `hr_only` (R2 naming); the
renderer was patched post-run for rendering only (key normalisation),
its synthetic self-tests pass 5/5, and it re-checks all three frozen
clauses from raw counts before rendering. No verdict, clause, item or
aggregate was changed by the patch.

Sealed corpus is regression-only from now on. Verdict comment rendered
locally; publication in issue #1 and PR for Khaled's validation pending
his presence (approval cards).
