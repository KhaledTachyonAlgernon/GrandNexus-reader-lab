"""Offline checks for lab_hopfield_retrieval (no embedding model needed)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from lab_hopfield_retrieval import build, hopfield_rank, structural_vec  # noqa: E402


def main():
    memory, queries = build()
    assert len(memory) == 48 and len(queries) == 96
    # structural encoding ignores content vocabulary: same structure,
    # disjoint words -> identical vector
    v1 = structural_vec("Every doctor is patient. Rex is a doctor.", "Is Rex patient?")
    v2 = structural_vec("All beekeepers are cheerful. Nora is a beekeeper.", "Is Nora cheerful?")
    assert v1 == v2, (v1, v2)
    # polarity flips the encoding
    v3 = structural_vec("No doctor is patient. Rex is a doctor.", "Is Rex patient?")
    assert v1 != v3
    # Hopfield ranking returns a permutation
    rank = hopfield_rank(memory, queries[0]["text"], queries[0]["query"])
    assert sorted(rank) == list(range(len(memory)))
    print("ALL OK")


if __name__ == "__main__":
    main()
