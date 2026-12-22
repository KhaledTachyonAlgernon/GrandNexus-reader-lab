# Replay PRs 107 and 108 offline

**Retired on 2026-12-22 with Khaled's authorization.** The 176 test items and their keys are now open for reproduction. Treat them as seen in every future evaluation. This release adds no new evidence from unseen data.

## Run

Copy this directory intact. From inside it, run either command with Python 3.10 or later. Verified on Windows with CPython 3.10.5 and 3.14.0. Only the standard library is needed. There is no package installation, network access, Git requirement, API key or model download.

```sh
python -I -S -B reproduce.py
python -I -S -B reproduce.py --scores-only
```

The first command verifies [SHA256SUMS](SHA256SUMS), checks the original commitments and source-only inputs, recomputes all reports from the archived predictions, and runs both frozen readers. Fresh predictions must match the archived output line for line, allowing Windows or Unix line endings. No original file is overwritten. The second command skips reader execution. Add `--run 107-initial`, `--run 107-replication` or `--run 108` to select one run. Package integrity is always checked first.

A successful command exits with code 0 and prints `VERIFIED`. Failure to reproduce exits nonzero. The historical PASS/STOP decisions are separate from the reproducibility check. To check a downloaded package independently, compare the input hashes with the linked **pre-run** commitments. SHA256SUMS records the release files, including outputs whose hashes were computed at packaging time.

## Evidence

| Evaluation | Tested commit | Pre-run commitment | Protocol and signed result |
|---|---|---|---|
| #107 initial, 80 rows | [041a055618e3409205273b2b16535232c81dd34e](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/041a055618e3409205273b2b16535232c81dd34e) | [B and key](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7907291739) | [333 and 334](107-initial/protocol.md) |
| #107 independent replication, 48 rows | Same commit and lessons | [B, key and groups](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7927243439) | [Issue 97](107-replication/protocol.md) |
| #108, 48 rows | [9bb76a8d72e6af084e6307c008ae8e84a1dfdc57](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/9bb76a8d72e6af084e6307c008ae8e84a1dfdc57) | [A, B, key and scoring code](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7927962483) | [335 and 336](108/protocol.md) |

In each folder, `B.jsonl` contains only the source field for the reader. Each line in `predictions.jsonl` corresponds to the same line in B and in the combined key. Predictions are the original stdout, including CRLF. Each arm outputs a rule or null for abstention. The scorer compares subject and logical equivalence over all valuations. Abstentions never count as exact. A complete pair requires two correct readings.

* **#107.** `sealed.jsonl` preserves each original batch together with its key. Its SHA-256 is `14e403010df341583b045d937d0c96ca802643d91e3479347626c95ccce908d3` for the first run and `8542bfa30678752c8204bae09f77449e333f9f13abe816d09a5bbec8c61ee61b` for the replication. Both source-only files were reconstructed from these rows. The [30 lessons](frozen/041a055/tools/reformulation_a.json) are shared. [Original scorer](107-initial/score333.py) and [replication scorer](107-replication/score_rep.py) compute the archived [initial report](107-initial/report.json) and [replication summary](107-replication/summary.json), including itemwise checks against [detail.json](107-replication/detail.json). The replication also includes the two evaluated [author files](107-replication/author-v2/) and checks their alignment.
* **#108.** [A](108/A.jsonl) contains 24 lessons. [B](108/B.jsonl) and the [combined key](108/key.jsonl) preserve the original order, groups and pairs. The joint digest `6c701a576339b8de081046e390860186114eb3286ce4f159038ac7a7d6b37b74` uses the length-prefixed A and key bytes in [evaluate335.seal](108/evaluate335.py). [Original hashes](108/expected.json) include separate SHA-256 values for each input. [Aggregation](108/aggregate335.py) reproduces the [summary](108/summary.json) and paired comparisons.
* **Software.** [frozen/](frozen/) contains the minimal execution files from the tested commits, copied byte for byte. Historical single-use launchers `run333.py` and `once335.py` are evidence of the original layout. Use `reproduce.py` for portable replay. It sends source-only records over stdin, never gold labels or pair metadata. The commands use `tools/reformulate.py --jsonl` for #107 and `tools/induce.py --lessons A.jsonl --jsonl` for #108 after the matching dry runs.

## Reference outcomes

Each cell gives exact readings / abstentions / errors / complete pairs.

| #107 group | N, no memory | R, first readings | V, confirmed rules |
|---|---:|---:|---:|
| Initial, 80 | 33 / 47 / 0 / 11 | 43 / 23 / 14 / 15 | 57 / 23 / 0 / 26 |
| Replication, inside, 24 | 2 / 22 / 0 / 0 | 15 / 2 / 7 / 6 | 22 / 2 / 0 / 10 |
| Replication, outside, 24 | 0 / 24 / 0 / 0 | 0 / 24 / 0 / 0 | 0 / 24 / 0 / 0 |

| #108 group | Z, no lessons | T, literal | F, free recombination | L, induced |
|---|---:|---:|---:|---:|
| Anchors, 16 | 0 / 16 / 0 / 0 | 16 / 0 / 0 / 8 | 16 / 0 / 0 / 8 | 16 / 0 / 0 / 8 |
| Transfer, 16 | 0 / 16 / 0 / 0 | 0 / 16 / 0 / 0 | 16 / 0 / 0 / 8 | 16 / 0 / 0 / 8 |
| Diagnostic, 16 | 0 / 16 / 0 / 0 | 0 / 16 / 0 / 0 | 0 / 16 / 0 / 0 | 0 / 16 / 0 / 0 |

All three original gates passed on their specified groups. The replication showed no coverage outside the fragment. In #108, free recombination tied induction on every group. The evidence supports transfer across the tested combinations and leaves the added value of induction over free recombination unresolved.
