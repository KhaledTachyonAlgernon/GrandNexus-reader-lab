"""Public controls for English rule retention, revision and proof alignment (342)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import rule_memory as rm  # noqa: E402

QUESTION = "Is Mira eligible?"
A = dict(op="tell", id="a", text="Mira is calm.")
B = dict(op="tell", id="b", text="If Mira is calm, she is eligible.")
C = dict(op="correct", id="b", new_id="c", text="Every calm pilot is eligible.")
D = dict(op="tell", id="d", text="Mira is a pilot.")
RELOAD = dict(op="reload")


def start(*events):
    book = rm.RuleMemory(QUESTION)
    for event in events:
        book.apply(event)
    return book


def cli(*args, lines=""):
    return subprocess.run([sys.executable, "-B", str(TOOLS / "rule_memory.py"), *args],
                          input=lines, capture_output=True, text=True, check=True)


class RuleMemoryTests(unittest.TestCase):
    def test_missing_condition_retracts_conclusion_until_supported(self):
        b = start(A, B)
        self.assertEqual(b.report()["result"]["sources"], ["a", "b"])
        self.assertEqual(b.apply(C), dict(answer="unknown", sources=[], blocked=[], change="verdict"))
        self.assertEqual(b.apply(D)["sources"], ["a", "c", "d"])
        self.assertEqual(b.apply(RELOAD)["change"], "stable")
        self.assertEqual(b.apply(dict(op="retract", id="a"))["answer"], "unknown")

    def test_same_meaning_different_forms(self):
        for phrase in ("If Mira is calm and a pilot, then she is eligible.",
                       "Mira is eligible if she is calm and a pilot.",
                       "Every pilot who is calm is eligible.",
                       "Anyone who is a pilot and calm is eligible."):
            with self.subTest(phrase=phrase):
                b = start(A, dict(B, text=phrase))
                self.assertEqual(b.report()["result"]["answer"], "unknown")
                self.assertEqual(b.apply(D)["sources"], ["a", "b", "d"])

    def test_polarity_and_conflict_recovery(self):
        b = start(A, D, dict(B, text="No calm pilot is eligible."))
        self.assertEqual(b.report()["result"]["answer"], "no")
        self.assertEqual(b.apply(dict(op="tell", id="e", text="Mira is eligible."))["answer"],
                         "contradictory")
        self.assertEqual(b.apply(RELOAD)["sources"], ["a", "d", "b", "e"])
        self.assertEqual(b.apply(dict(op="retract", id="b"))["sources"], ["e"])

    def test_explicit_negation_and_two_hops(self):
        b = start(A, dict(B, text="If Mira is calm and not ill, she is ready."),
                  dict(op="tell", id="r", text="If Mira is ready then Mira is eligible."))
        self.assertEqual(b.report()["result"]["answer"], "unknown")
        self.assertEqual(b.apply(dict(op="tell", id="s", text="Mira is not ill."))["sources"],
                         ["a", "b", "r", "s"])
        self.assertEqual(b.apply(dict(op="retract", id="s"))["answer"], "unknown")

    def test_scope_and_wrong_person_block_even_with_an_existing_proof(self):
        for phrase in ("If nurses are calm then they are eligible.", "If everyone is calm, Mira is eligible.",
                       "Mira is eligible if everybody is calm.", "Every non smoker is eligible.",
                       "Mira is a trainee nurse.", "If Bob is calm, he is eligible.",
                       "Mira is eligible only if she is calm.", "Mira is eligible unless she is ill.",
                       "Mira is calm or tall.", "Mira is calm. Mira is tall.", "Mira may be eligible.",
                       "If Mira is calm then Bob is eligible.", "She is calm."):
            with self.subTest(phrase=phrase):
                b = start(A, B)
                self.assertEqual(b.apply(dict(D, text=phrase)),
                                 dict(answer="review", sources=[], blocked=["d"], change="verdict"))
                self.assertIsNone(b.report()["proof"])

    def test_multi_blocker_and_replacement(self):
        b = start(A, B)
        row = b.apply(dict(C, text="Mira is eligible only if she is calm."))
        self.assertEqual(row["answer"], "review")
        self.assertEqual(b.apply(dict(D, text="Other is tall."))["change"], "support")
        self.assertEqual(b.apply(RELOAD)["blocked"], ["c", "d"])
        self.assertEqual(b.apply(dict(op="retract", id="c"))["blocked"], ["d"])
        self.assertEqual(b.apply(dict(C, id="d", new_id="final", text=B["text"]))["sources"], ["a", "final"])

    def test_duplicate_replacement_and_stale_packet(self):
        b = start(A, B, dict(A, id="another"))
        old = b.report()
        self.assertTrue(b.verify(old))
        row = b.apply(dict(op="retract", id="a"), explain=True)
        self.assertEqual((row["answer"], row["change"], row["sources"]), ("yes", "support", ["b", "another"]))
        self.assertFalse(b.verify(old))
        self.assertTrue(b.verify(row["evidence"]))
        row["evidence"]["active"][0]["text"] = "Mira is ill."
        self.assertFalse(b.verify(row["evidence"]))
        self.assertTrue(b.verify(b.report()))
        self.assertEqual(rm.audit(b.report()["proof"])["status"], "verified")

    def test_read_counts_are_real_invocations(self):
        for arm, expected in (("memory", 7), ("reread", 11), ("append", 8)):
            b = rm.RuleMemory(QUESTION, arm)
            with patch.object(rm, "read", wraps=rm.read) as counter:
                for e in (A, B, C, D, RELOAD):
                    b.apply(e)
                self.assertEqual(counter.call_count, expected)
                self.assertEqual(b.reads, expected)

    def test_no_partial_edits(self):
        b = start(A, B)
        before = b.dumps()
        with patch.object(rm, "audit", return_value={"status": "unsupported"}):
            with self.assertRaises(ValueError):
                b.apply(C)
        for e in (dict(C, id="missing"), dict(C, new_id="b"), dict(A), {"op": "reload", "id": "a"}):
            with self.assertRaises(ValueError):
                b.apply(e)
        self.assertEqual(b.dumps(), before)
        self.assertTrue(b.verify(b.report()))
        with self.assertRaises(ValueError):
            b.loads(before.replace("calm", "slow"))

    def test_only_text_and_operations_cross_a_process_boundary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "journal.json"
            cli("--ask", QUESTION, "--save-as", str(path),
                lines="tell a Mira is calm.\ntell b If Mira is calm, she is eligible.\nquit\n")
            saved = path.read_text(encoding="utf-8")
            self.assertNotIn("=>", saved)
            self.assertNotIn('"answer"', saved)
            result = cli("--resume", str(path), lines="correct b c Every calm pilot is eligible.\nshow\n")
            self.assertIn("Current answer: yes", result.stdout)
            self.assertIn("unknown (verdict)", result.stdout)
            self.assertIn("calm & pilot => eligible.", result.stdout)
            self.assertEqual(path.read_text(encoding="utf-8"), saved)

    def test_jsonl_comparison(self):
        line = json.dumps(dict(question=QUESTION, events=[A, B, C, RELOAD])) + "\n"
        rows = [json.loads(o) for o in cli("--jsonl", lines=line * 2).stdout.splitlines()]
        self.assertEqual(len(rows), 2)
        for r in rows:
            self.assertEqual(r["memory"], r["reread"])
            self.assertEqual(r["memory"][-1]["answer"], "unknown")
            self.assertEqual(r["append"][-1]["answer"], "yes")


if __name__ == "__main__":
    unittest.main()
