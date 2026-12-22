# PR 111 · Public verification and archived results

Run from the repository root in an environment with the core requirements.
The reference environment used Python 3.14.0, SymPy 1.14.0 and NX ref-2.3.

```sh
python -B tests_lab/repro/111/verify.py
```

The command checks the aggregate file and all three entry scripts against
SHA-256 digests after LF normalization, runs the public unit tests and the
provenance test, then prints the five public 2025 diagnostics. Some of these
demonstrate limitations of the historical modules. Seeing a diagnostic does
not certify that module for use in decisions. The script ends with the
**historical** complete-history counts. A digest mismatch or failed control
returns a nonzero exit code. Use the merged PR 111 revision to revisit this
snapshot if the tools change later.

| Protocol | Frozen entry point | Complete histories | What the comparison establishes |
| --- | --- | --- | --- |
| [338](../../../docs/sandbox/organes-2025.md) | [00d8164](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/00d8164c0be7884d795ae5083415d1d66078dccc) | native 8, adapter 32, direct 32 of 32 | The adapter tied direct arithmetic. The eight unsupported cases required abstention. |
| [340](../../../docs/sandbox/conclusion-registry.md) | [12df2c4](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/12df2c4169b19e6a5e4dfccc7b607ae675f790c7) | by occurrence 12, by text 8 of 12 | A request to withdraw a single occurrence needs its own ID. |
| [342](../../../docs/sandbox/rule-memory.md) | [4f68fd7](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/4f68fd786a60f344c3da57b8b1b8a514dc3a4312) | memory 16, reread 16, append 0 of 16 | Reusing readings saved 141 of 305 sentence reads. Elapsed time was not measured. |

[results.json](results.json) records the signed reports, aggregate counts and
input commitments. Each comparison counts pairs of complete histories, even
when several events concern the same correction. Errors and stale citations
can overlap. The under-review label is separate from logical uncertainty.

[P verified the originals](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7968325030)
by recomputing scores from saved predictions without another inference run.
The private-file digests are for the unmodified bytes and were recorded
after measurement. P retains those files, the inputs, answer keys and scoring
scripts outside Git. The public command cannot recompute private scores.
The digests allow file comparison, not authentication. No experimental API
or private file is required for public verification.
