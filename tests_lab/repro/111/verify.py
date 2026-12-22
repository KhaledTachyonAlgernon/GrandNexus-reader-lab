"""Verify PR 111's public archive and run public controls without private data."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS_SHA256_LF = "526d6f7942c227a566c29550d77ba69e6e6c31ddbe9782fb56fd57513f633916"


def content(path, expected):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} differs from the archived version")
    return data


def public_controls():
    subprocess.run([sys.executable, "-B", "-W", "ignore", "-m", "unittest",
                    "tests_lab.test_threshold_probe", "tests_lab.test_conclusion_registry",
                    "tests_lab.test_rule_memory", "tests_lab.test_audit_proof",
                    "tests_lab.test_audit_translation"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", "tests_lab/test_living_provenance.py"],
                   cwd=ROOT, check=True)
    trace = subprocess.check_output([sys.executable, "-B", "tests_lab/trace_2025.py"],
                                    cwd=ROOT, text=True)
    names = {line.partition(" ")[0] for line in trace.splitlines()}
    if not {"parsing", "forward", "hybrid", "dynamic", "current"} <= names:
        raise ValueError("incomplete public trace")
    print(trace, end="")


def main():
    archive = json.loads(content(HERE / "results.json", RESULTS_SHA256_LF))
    for run in archive["runs"]:
        content(ROOT / run["entry"], run["script_sha256_lf"])
    print("Archive and three entry script hashes match. Running public checks.", flush=True)
    public_controls()
    print("VERIFIED public controls only. Historical scores below, no private replay.")
    for run in archive["runs"]:
        counts = ", ".join(f"{name} {arm['exact_histories']}/{run['scenarios']}"
                           for name, arm in run["arms"].items())
        print(f"Protocol {run['protocol']} at {run['tested'][:7]} | complete histories | {counts}")


if __name__ == "__main__":
    main()
