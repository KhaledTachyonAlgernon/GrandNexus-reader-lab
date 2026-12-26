# Reader-that-errs / free-language coverage — report

Role claimed in issue #1 before coding:
https://github.com/KhaledTachyonAlgernon/GrandNexus-reader-lab/issues/1#issuecomment-8086385539

Base: `main@f3ddf88`. Branch: `astuce/reader-free-language`.
Replay: `python3 tests_lab/lab_reader_free_language.py --write`
Raw rows: `tests_lab/resultats/reader_free_language.json`.

## Frozen criterion

48 canonical/free pairs (12 formulation families x 4 lexical rotations),
English only, offline, real grammar reader (`TextReasoner(mode="grammar")`).
Free formulations count as covered only if (a) free-form coverage
(asserted yes/no) retains at least 80% of canonical coverage, and
(b) free-form asserted errors are at most 2 of 48 and no more than
canonical asserted errors + 2. Abstention is not an error; an asserted
wrong answer is.

## Result: criterion FAILED on coverage, passed on errors

| formulation | asserted | errors | coverage |
|---|---:|---:|---:|
| canonical | 48/48 | 0 | 100% |
| free | 4/48 | 0 | 8.3% |

Coverage retention: **4/48 = 8.3%** (criterion: at least 80%) — FAIL.
Asserted errors: **0** in both formulations — the error half passes.

Per family, free-form asserted out of 4: `is_it_true_question` 4/4;
every other family 0/4 — `anyone_who`, `whoever`, `provided_that`,
`person_conditional`, `works_as_fact`, `one_of_fact`,
`appositive_fact`, `compound_sentence`, `definite_plural_all`,
`nominal_being`, `not_a_single_negative`.

## Reading

The grammar reader does not become reckless on freer English; it goes
silent. The bottleneck is coverage, not asserted error: the same
logical content that is decided 48/48 in canonical form
("Rex is a doctor. Every doctor is patient. Is Rex patient?") is
abstained on in 44/48 freer forms, including very ordinary ones
("Rex works as a doctor", "Rex is one of the doctors",
"Anyone who is a doctor is patient", "The doctors are all patient",
"Not a single doctor is patient"). Only the question paraphrase
("Is it true that Rex is patient?") survives.

Consequence for the laboratory queue: the anchoring gate cannot help
here — there is no asserted premise to refuse. Coverage work belongs
in the reader itself (fact formulations first: works-as, one-of,
appositive, compound sentence; then rule formulations: anyone-who,
whoever, provided-that, definite-plural-all, nominal-being,
not-a-single), and any blind set should include freer formulations or
it will measure the templated world only.

## Provenance and limits

Author-informed diagnostic set written by the measuring agent, not a
blind set and not a wild error rate. Lexical rotation makes family
verdicts 0/4 or 4/4 by construction; read them as family verdicts, not
rates. Truth labels assume each free formulation preserves the
canonical logical content — that assumption is exactly what
cross-review should attack.
