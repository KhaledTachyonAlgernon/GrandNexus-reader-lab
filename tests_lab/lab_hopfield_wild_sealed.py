#!/usr/bin/env python3
"""One-shot sealed wild-phrasing Hopfield retrieval run.
Usage: run_hopfield_wild.py <sha256-of-sealed-corpus>
Refuses on fingerprint mismatch or existing results. Aggregate only;
no item text printed. Arms/features frozen as PR #11."""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "GrandNexus-reader-lab")
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tests_lab"))
CORPUS = os.path.join(HERE, "hopfield-wild-corpus-sealed.json")
RESULTS = os.path.join(HERE, "hopfield-wild-results.json")

def main():
    if len(sys.argv) != 2:
        print("usage: run_hopfield_wild.py <sha256>"); return 2
    blob = open(CORPUS, "rb").read()
    sha = hashlib.sha256(blob).hexdigest()
    if sha != sys.argv[1]:
        print("REFUSED: fingerprint mismatch"); return 2
    if os.path.exists(RESULTS):
        print("REFUSED: results exist (one-shot)"); return 2
    queries = json.loads(blob)
    assert len(queries) == 96
    from lab_hopfield_retrieval import build, hopfield_rank, tfidf_rank, embedding_ranks, score
    from grandnexus.cognition.experience import Experience, ExperienceMemory
    memory, _ = build()
    assert len(memory) == 48
    mem_obj = ExperienceMemory([Experience(text=m["text"], query=m["query"], program="", expected="")
                                for m in memory])
    arms = {
        "tfidf": score(memory, queries, [tfidf_rank(mem_obj, memory, q["text"], q["query"]) for q in queries]),
        "hopfield_structural": score(memory, queries, [hopfield_rank(memory, q["text"], q["query"]) for q in queries]),
    }
    model = os.path.expanduser("~/workspace/goals/grandnexus/proposer/models/nomic-embed-text-v1.5.Q4_K_M.gguf")
    arms["embeddings_nomic"] = score(memory, queries, embedding_ranks(memory, queries, model))
    h = arms["hopfield_structural"]["top1"]
    c1 = h >= arms["tfidf"]["top1"] + 0.10
    c2 = h >= arms["embeddings_nomic"]["top1"] + 0.10
    verdict = "PASS" if (c1 and c2) else "FAIL"
    out = {"corpus_sha256": sha, "n_queries": 96, "n_memory": 48,
           "arms": arms, "clause1_vs_tfidf": c1, "clause2_vs_embeddings": c2,
           "verdict": verdict}
    with open(RESULTS, "x") as f:
        json.dump(out, f, indent=1)
    for name, s in arms.items():
        print(f"{name}: top1={s['top1']:.3f} recall@3={s['recall3']:.3f} MRR={s['mrr']:.3f}")
        print(f"  per-family top1: {s['per_family_top1']}")
    print(f"clause1 hopfield >= tfidf+10pts: {h:.3f} vs {arms['tfidf']['top1']:.3f} -> {'MET' if c1 else 'NOT MET'}")
    print(f"clause2 hopfield >= embeddings+10pts: {h:.3f} vs {arms['embeddings_nomic']['top1']:.3f} -> {'MET' if c2 else 'NOT MET'}")
    print("VERDICT:", verdict)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
