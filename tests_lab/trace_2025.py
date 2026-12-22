"""Reproduce the 2025 mechanism checks with public toy data only.

This prints observations, not assertions that known historical defects should
be preserved. Nothing here is an inference provider, benchmark or startup hook.
"""
import json
import logging
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from threshold_probe import (InferenceStrategy, Rule, SymbolicEngine,  # noqa: E402
                             WorkingMemory, WorkingMemoryConfig, atom, sp)
from grandnexus.cognition.living import LivingMemory  # noqa: E402
from grandnexus.cognition.reasoning.hybrid_inference import (  # noqa: E402
    HybridInferenceEngine, HybridMode, InferenceQuery, SymbolicConstraint,
)
from grandnexus.cognition.reasoning.uncertainty import UncertaintyManager  # noqa: E402
from grandnexus.memory.semantic import (  # noqa: E402
    Concept, Relation, RelationType, SemanticMemory, SemanticMemoryConfig,
)


def parsing():
    parser = sp.SymbolicParser()
    engine = SymbolicEngine(symbolic_parser=parser)
    comparison = parser.parse("x >= 2 + 5")
    expressions = ("5 > 3", "800 > 1000")
    return dict(sympy=sp.HAS_SYMPY, sum=parser.evaluate(parser.parse("2 + 5")),
                comparison_ast=str(comparison.ast),
                native=[parser.evaluate(comparison, {"x": i}) for i in [6, 7, 8]],
                formula_strings=[str(engine.parse_formula(x)) for x in expressions],
                equivalence_bidirectional=engine.parse_rule("a <=> b").bidirectional)


def forward():
    engine = SymbolicEngine()
    kb = engine.knowledge_base
    a, b, c, other = [atom(s, s) for s in ("start", "middle", "end", "other")]
    engine.add_rule(Rule(premises=[a], conclusion=b), source="first")
    engine.add_rule(Rule(premises=[b], conclusion=c), source="second")
    engine.add_fact(a, source="original")

    def decide():
        r = engine.prove(c, InferenceStrategy.FORWARD_CHAINING)
        return r.success, len(r.inference_steps)

    initial = decide()
    backward = engine.prove(c).success
    engine.add_fact(other, source="alternative")
    engine.add_rule(Rule(premises=[other], conclusion=b), source="third")
    kb.remove_fact(a.entity_id)
    alternative = decide()
    kb.remove_fact(other.entity_id)
    final = decide()
    engine.add_fact(a, source="one")
    engine.add_fact(atom("start", "copy"), source="two")
    duplicate = len(kb.facts)
    return dict(forward_then_alternative_then_neither=[initial, alternative, final],
                default_two_steps=backward, dependency_keys=len(kb.dependencies),
                same_fact_from_two_sources=duplicate, source_left=kb.provenance[a.entity_id])


def hybrid():
    backend = SymbolicEngine()
    engine = HybridInferenceEngine(symbolic_engine=backend)

    def query(enabled):
        return InferenceQuery(known_facts={"ready": True} if enabled else {},
                              target_variables={"open"},
                              constraints=[SymbolicConstraint("r", "ready -> open")],
                              hybrid_mode=HybridMode.ITERATIVE, max_inference_depth=1, use_llm=False)

    try:
        q = query(True)
        before = engine.process_query(q).answers
        q.known_facts.pop("ready", None)
        remaining = dict(q.known_facts)
        reused = engine.process_query(q).answers
        fresh = engine.process_query(query(False)).answers
        return dict(backend_has_solve=hasattr(backend, "solve"), before=before,
                    caller_facts_after_pop=remaining, reused=reused, fresh=fresh)
    finally:
        engine.stop()


def dynamic():
    wm = WorkingMemory(WorkingMemoryConfig())
    manager = UncertaintyManager(working_memory=wm)
    key = manager.create_belief("wet", uncertainty_value=0.25, source="report")
    prior_index = sorted(k for k, v in manager.belief_index.items()
                         if k.startswith("probability:") and key in v)
    manager.update_belief(key, 0.75, evidence={"source": "correction"})
    store = SemanticMemory(SemanticMemoryConfig())
    for name in ("rook", "bird", "animal"):
        store.add_concept(Concept(name, name))
    kind = RelationType.IS_A
    store.add_relation(Relation("ab", "rook", kind, "bird", transitive=True))
    store.add_relation(Relation("bc", "bird", kind, "animal", transitive=True))
    before = store.infer_relation("rook", kind, "animal")
    store.remove_relation("bc")
    return dict(prior_index=prior_index, current_probability=manager.get_belief(key).probability,
                probability_index=sorted(k for k, v in manager.belief_index.items()
                                         if k.startswith("probability:") and key in v),
                working_probabilities=[item.content.get("probability") for item in wm.get_all_items()],
                semantic_path=[before, store.infer_relation("rook", kind, "animal")])


def current():
    # Compare open-world retraction and persistence on the current reader.
    memory = LivingMemory(reader="grammar")
    premise = "Ada is a pilot."
    for i, line in enumerate([premise, "Every pilot is a driver.", "Every driver is patient."]):
        memory.tell(line, session=i)

    def ask(m):
        r = m.ask("Is Ada patient?", detail=True)
        return r["answer"], [s["journal"] for s in r["support"]]

    before = ask(memory)
    memory.retract(premise)
    after = ask(memory)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "journal.json"
        memory.save(path)
        restored = LivingMemory(reader="grammar")
        restored.load(path)
        return dict(before=before, after=after, reloaded=ask(restored))


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    for check in (parsing, forward, hybrid, dynamic, current):
        print(check.__name__, json.dumps(check(), sort_keys=True, default=str))
