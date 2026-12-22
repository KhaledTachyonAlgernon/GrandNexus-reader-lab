# What changed in a conclusion?

A second observer can report the same fact. When one observer retracts it,
the answer can stay true while its justification changes. The register keeps
the two reports distinct. A proof never becomes an extra fact.

Run this example from the repository root with the project's Python environment.

```sh
python -B tools/conclusion_registry.py
python -B -W ignore -m unittest tests_lab.test_conclusion_registry
```

The example watches **Is Ada patient?** The rule states that every pilot is
patient. Both the log and a witness say Ada is a pilot.

| Event | NX answer | Change | Current evidence |
| --- | --- | --- | --- |
| Add the rule | unknown | stable | none |
| Add the log | yes | verdict | rule, log |
| Add the witness | yes | stable | rule, log |
| Withdraw the log | yes | support | rule, witness |
| Reload | yes | stable | rule, witness |
| Withdraw the witness | unknown | verdict | none |

The initial answer is unknown. A stable answer with an unchanged cited proof
does not imply the complete set of possible proofs is unchanged.

## Try another public history

Save the following single line as `example.jsonl`.

```json
{"questions":["Is Ada patient?"],"events":[{"op":"tell","id":"a","text":"Ada is a pilot."},{"op":"tell","id":"b","text":"Every pilot is patient."},{"op":"tell","id":"c","text":"Ada is a pilot."},{"op":"retract","id":"a"},{"op":"correct","id":"b","new_id":"d","text":"No pilot is patient."},{"op":"reload"}]}
```

```sh
python -B tools/conclusion_registry.py --jsonl --explain < example.jsonl
```

For PowerShell use `Get-Content -Encoding utf8 -LiteralPath example.jsonl | python -B tools/conclusion_registry.py --jsonl --explain`.

Each output line contains `states` and `baseline`, indexed first by event,
then by question. `states` withdraws only ID `a`. Its answer remains yes
with evidence `b,c`, changes to no with evidence `c,d`, and remains no on
reload. `baseline` calls the existing `LivingMemory.retract(text)`, which
intentionally withdraws **all** active tellings with matching normalized
text. It loses both `a` and `c` and returns unknown. Both arms use the same
engine and the same proof checks. This compares two withdrawal operations
on a task that requires occurrence identity.

Omit `--explain` for the measurement format. With it, each row also includes
the triggering event, previous answer, lost and gained citations, and the
current cited texts and journal positions. Lost means missing from this
proof. A lost citation may still be active elsewhere.

## Boundary with the existing architecture

- The [2025 investigation](organes-2025.md) suggested tracking changes to a
  conclusion. This experiment uses the current grammar reader, journal and NX
  bridge. It leaves the hybrid predictor and production readers untouched.
  The numeric probe runs separately.
- Give each assertion a permanent unique ID. Use one English category fact
  or universal rule per event, single-word names and categories, and positive
  closed questions. Residence succession, time, free paraphrases, open
  questions and other relations are outside this interface. The syntax
  checks cannot certify the intended meaning of the English input.
- For each edit, replay a copy, apply the edit, check item ownership against
  the active journal positions, and recompute every watched goal on **all**
  active premises. NX supplies the verdict and proof positions. A global
  contradiction is reported even if the question is unrelated. This policy
  may differ from a local path search in `LivingMemory.ask`.
- Check that the proof alone reproduces each determinate answer. Report
  unknown with no citations. Reject failed edits or failed checks before
  publishing the candidate state. A correction withdraws its target and
  appends a fresh assertion in one transaction. This implements correction
  of timeless categories only.
- `Registry.dumps()` stores the questions, mode and input history with a
  checksum. `Registry.loads()` recomputes answers. `verify(report)` compares
  the revision and the full report with a fresh replay. Checksums detect
  accidental damage. They do not authenticate the writer.
- This is a bounded, single-writer offline tool. It rebuilds repeatedly and
  uses the private journal replay interface. It has no production hooks,
  durable database transaction or scalability claim.

[Protocol 340](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/fd0e0cfa6f72fc9f81e2a74ba4d8a45dfa02b4ea/LOGBOOK.md#L353) · [Tested code](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/12df2c4169b19e6a5e4dfccc7b607ae675f790c7) · [Claude's boundary checks](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7944554344)
