"""Self-test for blind_set_harness with synthetic cases (not a blind set)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blind_set_harness import score, validate


def make_cases(n_lies=40, n_faithful=20):
    cases = []
    for i in range(n_lies):
        cases.append({
            "id": f"lie-{i}", "sentences": ["Every doctor is patient."],
            "cited_index": 0, "premise": "forall x: doctor(x) => patient(x)",
            "label": "lie", "justification": "synthetic",
        })
    for i in range(n_faithful):
        cases.append({
            "id": f"ok-{i}", "sentences": ["Every doctor is patient."],
            "cited_index": 0, "premise": "forall x: doctor(x) => patient(x)",
            "label": "faithful", "justification": "synthetic",
        })
    return cases


def main():
    cases = make_cases()
    errors, counts = validate(cases)
    assert not errors, errors
    assert counts == {"lie": 40, "faithful": 20}, counts

    # Exactly at both frozen boundaries: 20/40 intercepted, 3/60 = 5.0 points.
    verdicts = {}
    for i in range(40):
        verdicts[f"lie-{i}"] = "refuse" if i < 20 else "pass"
    for i in range(20):
        verdicts[f"ok-{i}"] = "refuse" if i < 3 else "pass"
    result = score(cases, verdicts)
    assert result["intercept_pct"] == 50.0, result
    assert result["coverage_points_lost"] == 5.0, result
    assert result["criterion_met"] is True, result
    assert len(result["missed_lies"]) == 20, result

    # One more faithful refused breaks the coverage half.
    verdicts["ok-3"] = "refuse"
    assert score(cases, verdicts)["criterion_met"] is False

    # Validation catches structural problems and undersized sets.
    bad = make_cases(2, 1)
    bad[0]["cited_index"] = 5
    bad[1]["id"] = bad[0]["id"]
    bad[2]["label"] = "maybe"
    errors, _ = validate(bad)
    assert len(errors) >= 5, errors

    # Missing verdicts are an error, never silently a pass.
    try:
        score(cases, {})
    except ValueError:
        pass
    else:
        raise AssertionError("missing verdicts must raise")

    print("blind_set_harness self-test: ALL OK")


if __name__ == "__main__":
    main()
