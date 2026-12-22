# Reproducing retired GrandNexus evaluations

[PRs 107 and 108](107-108/README.md) include all three retired batches, their answer keys, archived predictions and offline replay. Run `python -I -S -B tests_lab/repro/107-108/reproduce.py` from the repository root.

For future evaluations, preserve the original bytes, answer key, assignments, SHA-256 commitments, preregistration, exact revisions, teaching data, scorer, dependencies, commands and raw results in durable private storage. Check the original scores before release. Publish only after explicit authorization and permanent retirement of the batch. Published items remain available for reproduction and regression checks. New blind claims require fresh unseen material.
