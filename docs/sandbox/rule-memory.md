# From an English sentence to a revised answer

A public example asks whether Mira is eligible. A correction adds a
requirement that the evidence did not establish. The old proof must stop
working, even though its original reasoning was valid.

Run these commands from the repository root with the project's Python environment.

```sh
python -B tools/rule_memory.py
python -B tools/rule_memory.py --ask "Is Mira eligible?" --save-as mira.json
```

The first command runs the built-in demo. The second opens a local session.
Enter one line at a time. Choose a new filename if `mira.json` already exists.

```text
tell fact Mira is calm.
tell policy If Mira is calm, she is eligible.
correct policy update Every calm pilot is eligible.
show
tell license Mira is a pilot.
quit
```

| Step | Answer | Evidence |
| --- | --- | --- |
| Tell the fact | unknown | No applicable rule |
| Add the first rule | yes | fact, policy |
| Replace that rule | unknown | Pilot status is missing |
| Add the missing fact | yes | fact, update, license |

At the first `show`, check that `update` reads `calm & pilot => eligible.`
and that the old rule is absent. On quit, the session saves the original
sentences and edits with a checksum. The file is local plaintext. It contains
the full history, including withdrawn statements. Use public examples.

```sh
python -B tools/rule_memory.py --resume mira.json
```

```text
show
retract license
correct update uncertain Mira is eligible only if she is calm.
show
correct uncertain final If Mira is calm, she is not eligible.
reload
quit
```

The saved history initially yields **yes**. Withdrawing the license restores
**unknown**. The unsupported direction of “only if” triggers **review** and
identifies `uncertain`. The final correction makes the answer **no** even
after reload. Use `--save-as` with another new file to keep these edits.
Without it, the input file stays unchanged.

## Evidence and comparisons

For the machine interface, save this one public line as `example.jsonl`.

```json
{"question":"Is Mira eligible?","events":[{"op":"tell","id":"a","text":"Mira is calm."},{"op":"tell","id":"b","text":"If Mira is calm, she is eligible."},{"op":"correct","id":"b","new_id":"c","text":"Every calm pilot is eligible."},{"op":"reload"}]}
```

```sh
python -B tools/rule_memory.py --jsonl --explain < example.jsonl
```

On PowerShell use `Get-Content -Encoding utf8 -LiteralPath example.jsonl | python -B tools/rule_memory.py --jsonl --explain`.
Each output line contains the results after every event in the same order.

- `memory` keeps each reading by immutable occurrence ID. A reload rebuilds
  the readings of the remaining active sentences from the event log.
- `reread` runs the same reader on every active sentence after every edit.
  It checks whether reuse affected the conclusion or its evidence.
- `append` keeps superseded and withdrawn sentences as well. In this example
  it still says **yes** using the obsolete rule after correction.
- `reads` counts calls to the sentence adapter, including rejected text and
  reloads. It excludes journal scans, question parsing, reasoning, proof
  checks and serialization. Each edit still scans the event log and solves
  the entire active theory again.

Every row includes the answer, cited IDs, IDs blocking a decision, and a
change label. A changed answer takes precedence over a change in evidence.
The optional `--explain` includes the old answer, the triggering event, all
current sentences, their NX clauses or rejection reasons, and a proof packet
when the text is understood. Match `s1`, `s2`, etc. to the positions in the
active list, starting at one. Those positions can change after a withdrawal.
The original occurrence IDs remain stable. The revision digest includes the
arm name, so it differs even when two arms have identical decisions and
proofs. In Python, `book.verify(report)`
checks the current report against a fresh replay. Checksums cannot establish
who wrote the sources.

## Scope of the experiment

One named subject per history, one positive category question, one English
sentence per ID, single-word predicates, and at most two conditions and
one consequence per rule. The current reader recognizes a limited set of
forms such as “Every calm pilot is eligible” and “If Mira is calm and not
ill, she is eligible.” A missing fact does not prove its negation. An
inconsistent active theory yields **contradictory** even for an unrelated
query. A rejected active sentence suspends the whole decision until that
source is corrected or withdrawn. At most 80 sentences per arm.

The existing controlled reader supplies each clause. The adapter binds the
subject to the question and checks the scope and number of clauses. NX
recomputes the answer. The proof auditor checks it against the resulting
formal theory. This checks logical consequences only. A shared translation
mistake can survive both rereading and the proof audit. The independent
answer key tests the full path on a small, bounded sample.

[Claude's public checks](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7945197802)
on the frozen version put all six identified scope failures into review.
The reader also deferred six of fourteen ordinary public sentences. This
exploratory sample illustrates the coverage cost of a narrow input language.
It is separate from the independent experiment.

This sandbox reuses the [register's](conclusion-registry.md) event fields,
checksums and change labels. Conjunctions go directly through the existing
controlled reader and NX instead of being flattened into a unary category.
The sandbox leaves the production memory and engine unchanged.

[Protocol 342](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/58e88465dc23ed18957312a8bb55b9e5ae870e51/LOGBOOK.md#L355) · [Tested revision](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/4f68fd786a60f344c3da57b8b1b8a514dc3a4312) · [Claude's public boundary checks](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7945029480)
