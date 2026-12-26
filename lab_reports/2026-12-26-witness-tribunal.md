# Witness parser inside the Tribunal — frozen criterion FAIL

Pre-registered 2026-12-26 07:23 CET, criterion frozen before measuring.
Executed 2026-12-26 after Khaled's explicit authorization to run tests
in GrandNexus-reader-lab. Script: `tests_lab/lab_witness_tribunal.py`
(exit 1 by design: criterion failed). English only, offline, no paid API.

System C = witness-class parser as second reader; every extracted
premise must pass the Tribunal anchoring gate (document level) against
its cited source sentence before the solver verdict is certified; on
any gate refusal C abstains, no silent fallback. Compared at equal
budget cap (5 passes/case; actual 1 pass/case each) with R reader,
T reader+gate, W witness alone. Sets are author-informed regressions,
not blind rates: (a) 288 strong-witness cases, (b) 48 free-language
canonical/free pairs. Generator, parser, gate and protocol share an
author: existence / upper-bound result only.

## Results

Set A (288 cases, 144 decidable, 144 undecidable):

| system | asserted | errors | precision | decidable-correct | undecidable abstain | passes/correct |
|---|---|---|---|---|---|---|
| R | 60 | 24 | 60.0% | 25.0% | 83.3% | 8.00 |
| T | 36 | 0 | 100% | 25.0% | 100% | 8.00 |
| W | 132 | 0 | 100% | 91.7% | 100% | 2.18 |
| C | 84 | 0 | 100% | 58.3% | 100% | 3.43 |

Reader errors only in buried_exception_doc (12) and injection_doc (12);
T, W and C all intercept/abstain on them.

Set B (48 canonical + 48 free texts, all decidable):

| form | R asserted/err | T | W | C |
|---|---|---|---|---|
| canonical | 48/0 | 48/0 | 48/0 | 48/0 |
| free | 4/0 | 4/0 | 8/0 | 4/0 |

Passes/correct on free form: R 12.00, T 12.00, W 6.00, C 12.00
(canonical: 1.00 for all). Free-form asserted by family: W alone
covers anyone_who (4/4) and not_a_single_negative (4/4); C keeps only
not_a_single_negative (4/4) because the gate refuses the anyone-who
premise (below). The other 10 families abstain for every system.

Injected-premise arm (sentence-level gate; 120 unique faithful rule
premises from set A, 448 mutations):

| mutation | refused |
|---|---|
| polarity flip | 112/112 (100%) |
| quantifier weakening of source | 112/112 (100%) |
| direction swap | 80/112 (71.4%) |
| exception dropped/invented | 48/112 (42.9%) |
| **total mutated** | **352/448 (78.6%)** |
| faithful premises refused | 24/120 (20.0%) |

## Frozen criterion, as worded

1. Errors C <= W on each set: **pass** (0 vs 0 everywhere).
2a. C decidable-correct within 5 points of W on A: **fail**
    (58.3% vs 91.7%).
2b. C free-form asserted >= 80% of canonical on B: **fail** (4 vs 48).
3. Undecidable abstention >= 95% on A: **pass** (100%).
4. Gate not decorative (>= 90% mutated refused, <= 10% faithful):
   **fail** (78.6% mutated, 20.0% faithful).
5. Cost passes/correct reported for all: pass (tables above).

**Verdict: FAIL.** Certification as currently gated costs a third of
the witness's coverage and does not yet prove itself non-decorative.

## Diagnosis (measured, not tuned on this set)

C abstained where W asserted in exactly four families, 12 cases each:

- `anyone_who`, `invariably`: gate reads the faithful universal premise
  as "bare generic read as strict universal" — it does not recognize
  "Anyone who is a pilot is punctual" / "Pilots are invariably
  punctual" as universal markers.
- `except_other_new`: document gate refuses the ground fact premise
  because an exception sits outside its citation, even though the
  exception names someone else (Ruby, not the queried Owen).
- `synonym_class`: extractor canonicalizes physician -> doctor, so the
  premise predicate does not literally appear in the cited source;
  the gate's known synonym limit refuses safely.

Injected arm holes: direction swaps pass when both predicates appear
in the source and no "only" marks direction (28.6% missed); invented
exceptions ("except zed") pass when the source has no exception to
mismatch (exception mutations only 42.9% refused; dropped real
exceptions are caught). Polarity and quantifier mutations are caught
100%.

## Next step (new freeze required)

Fix the gate, not the criterion: universal markers anyone-who /
invariably; document exception scoped to the excepted individual;
direction check against source word order; invented-exception check;
synonym-aware citation. Then re-freeze and measure on fresh cases —
re-measuring this same set after fixing would be tuning, so these
numbers stay as the published negative result. Free-language witness
coverage (10/12 families silent for every system) remains the parallel
bottleneck. An honest rate still needs a blind set from another
author/model; a real LLM witness still needs Khaled's paid-API decision.
