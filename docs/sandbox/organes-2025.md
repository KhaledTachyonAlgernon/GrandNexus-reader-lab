# Which 2025 components survive a change of evidence?

The project goal is to **read, retain, reason over and revise natural-language rules with checkable evidence**, making fewer asserted errors than a language model with a conventional solver at comparable coverage. This pilot isolates one link: changing a numeric input to a positive rule. It does not evaluate a language model, learn English from examples, or implement a tax domain.

## Run the public example

Use the repository Python environment with SymPy (tested with Python 3.14.0, SymPy 1.14.0, NX ref-2.3). Run from the repository root. No model or network is required.

```sh
python -B tools/threshold_probe.py --dry-run
python -B tools/threshold_probe.py
python -B tests_lab/trace_2025.py
python -B -W ignore -m unittest tests_lab.test_threshold_probe tests_lab.test_audit_proof tests_lab.test_audit_translation
```

The example keeps one rule while a load changes from 8 to 7 to 9. The rule says the gate is open if the load is at least 3 + 5. At 7, this rule no longer proves the gate is open. It says nothing about whether the gate is closed. At 9, the support has to name the third reading, even though the formal proof looks identical to the first one.

For an interactive trial run `python -B tools/threshold_probe.py --jsonl --explain` and supply one object per line. This is public demonstration material.

```json
{"rule":"If the load is at least 3 + 5, the gate is open.","before":8,"after":7}
```

The input is one controlled English conditional. Metric, subject and predicate each occupy a single word. The comparisons are *at least*, *at most*, *more than*, *less than* and *exactly*. The limit is a nonnegative integer or one addition, nonnegative subtraction or multiplication of two integers. Inputs and operands range from 0 to 999. The caller supplies one measurement stream already matched to the rule's metric. No unit conversion, multiple rules, exceptions, disjunctions or arbitrary expression evaluation. Lexical matching does not certify the meaning of arbitrary words. A failed parse abstains. Never send raw user text to the historical mathematical parser.

## What runs

1. A fixed reader extracts the slots. Only integer literals and a small set of constants selected by the code reach SymPy. All arms get the same slots. **raw** uses `SymbolicParser.evaluate`. **legacy** uses the actual parsed relation, checks the variable and operator, substitutes the observation and accepts only a definite Boolean. **plain** uses ordinary integer operations. The comparison isolates the parser adapter only. The other historical components are shared.
2. [WorkingMemory](../../grandnexus/memory/working.py) holds the rule and active observation. [Session.observe](../../tools/threshold_probe.py) withdraws the previous guard even when the new value is equal. The checked guard is a temporary premise. [SymbolicEngine](../../grandnexus/cognition/reasoning/symbolic_engine.py) uses a typed atom, a typed rule and forward chaining. The proof step must refer to the current fact and the stored rule.
3. [NX](../../grandnexus/nexus_logic/core.py) independently decides the grounded implication and [the auditor](../../tools/audit_proof.py) checks logical support. These checks are relative to the generated program. The packet alone cannot authenticate a measurement or prove translation fidelity. Given the trusted source text and raw event history, `verify` recalculates the arithmetic through the plain path and checks the entire current evidence, including the source identity. The independent measurement scores each arm separately. No correct answer from a control is substituted for a failed prediction.
4. The sandbox stores the current state in memory. Replay takes raw events, never an old conclusion. The current [LivingMemory](../../grandnexus/cognition/living.py) already provides a journal and durable replay. The prototype does not enable a new production memory.

## Executable comparison

Run [trace_2025.py](../../tests_lab/trace_2025.py) to repeat the public observations below. These are diagnostic examples, not estimates of prevalence. The original source files are unchanged.

| Mechanism | Observation on this revision | Consequence |
|---|---|---|
| [SymbolicParser](../../grandnexus/cognition/perception/symbolic_parser.py) | Computes 2 + 5. Builds the relational tree for x ≥ 7. After substitution the Boolean has no numeric evalf, and native evaluation returns None at 6, 7 and 8. | Retain typed comparisons as an experimental path. Do not equate parse success with a decision. |
| SymbolicEngine and KnowledgeBase | A two-step forward proof survives losing one of two independent paths and disappears after losing both. The default backward path fails initially. The dependency table stays empty. Equal copies of a fact collapse to one source. | Recompute support from active premises. Distinguish an alternative derivation from two independent sources for the same fact. |
| [HybridInferenceEngine](../../grandnexus/cognition/reasoning/hybrid_inference.py) | Calls a missing solve method and falls back. ITERATIVE writes conclusions into the caller's known facts. Removing the premise from the same object leaves the answer. A fresh request loses it. | Exclude it from evidence. Preserve the idea of trying multiple strategies with isolated inputs and a common checker. |
| [UncertaintyManager](../../grandnexus/cognition/reasoning/uncertainty.py) | The belief moves from 0.25 to 0.75. Its probability index stays at 0.2 and working memory holds both values. | Belief history needs explicit version and current-source semantics before reuse. |
| [SemanticMemory](../../grandnexus/memory/semantic.py) | A two-edge IS_A inference disappears when the second edge is removed using enum relations. | Keep this as a candidate for retrieving paths. The isolated test makes no guarantee about mirrored graph state. |
| LivingMemory | The grammar reader gives yes with three cited statements, then unknown with empty support after retraction, including after reload. | Keep the current journal as the reference for persistence and source replay. |

The initial suspicion that the public formula parser collapses two numeric comparisons with the same operator did not reproduce on the two ground examples. The path forces logical parsing. The equivalence separator issue did reproduce: `parse_rule` treats `<=>` as one-way. Neither path is used to compile the numeric guard. [Claude's parallel observations](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7943619118) include additional failure modes from an environment without SymPy. They are separate from the independent test.

## Decision basis

The [frozen protocol](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/ceab0b868d9a14a728d173513cb477f17ccaffcd/LOGBOOK.md#L351) compares guard evaluation and the resulting conclusions. A correct unknown is distinct from a correctly evaluated false guard. A discarded assertion and an invented assertion must not cancel in a net score. [P's input commitment](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7943576786) keeps these examples separate from the public trace.

[P's single offline pass](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7943860013) at [00d8164](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/00d8164c0be7884d795ae5083415d1d66078dccc) exercised 24 scenarios with two supported states each and eight nearby unsupported scenarios. Subject to the restricted reader, the measured counts were:

| Evaluator | Correct conditions / 48 | Correct answers / 48 | Correct citations / 48 | Complete supported scenarios / 24 | Incorrect yes |
|---|---:|---:|---:|---:|---:|
| Native evaluation | 0 | 24 | 24 | 0 | 0 |
| Typed adapter | 48 | 48 | 48 | 24 | 0 |
| Direct integer operations | 48 | 48 | 48 | 24 | 0 |

All arms abstained on all 16 unsupported states. For both working evaluators, ten conclusions became provable, six lost support, four stayed provable with renewed citations, and four stayed unknown. The native arm offered no affirmative coverage. No assertions were wrong. An absence of errors at zero coverage is not evidence of superior reliability.

**Decision.** The functional gate passed. Use direct integer operations for this small arithmetic subset. The historical relational representation works with the adapter but adds no observed predictive benefit. Keep the 2025 components isolated behind this demonstration. A future comparison needs the same source histories and comparable coverage for GrandNexus and the model-plus-solver control. In particular, test that removing one of two independent sources for an identical premise preserves the other support, while removing the last source withdraws the conclusion.

The private evaluation data and answer key stay with P. The public trace and unit tests can be rerun independently. Prior experiments [107 and 108](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/tree/ce138c140e5e66bc9448b02f9a0f8c74374a029a/tests_lab/repro/107-108) are retired, reproducible references only.
