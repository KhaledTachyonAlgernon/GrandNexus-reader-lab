"""Public tests for the one-person controlled-English source check."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_translation import inspect  # noqa: E402


def run_case(source, program="calm. calm => eligible. ? eligible.", claim="yes", used=("s1", "s2")):
    return inspect(dict(source=source, program=program, claim=claim, used=list(used)))


class SourceControls(unittest.TestCase):
    def test_same_proof_different_text(self):
        for phrase in ("Every pilot who is calm is eligible.", "Every calm pilot is eligible.",
                       "All calm pilots are eligible.", "If Mira is calm and a pilot, she is eligible.",
                       "Anyone who is a pilot and calm is eligible.",
                       "Mira is eligible if she is calm and a pilot."):
            with self.subTest(phrase=phrase):
                source = "Mira is calm. " + phrase
                r = run_case(source)
                self.assertEqual((r["proof_status"], r["status"], r["after"]),
                                 ("verified", "fragile", "unknown"))
                gap, = r["gaps"]
                self.assertEqual(source[gap["start"]:], phrase)
                self.assertTrue(gap["in_proof"])
                self.assertEqual(gap["missing"], ["pilot"])
                self.assertEqual(r["question"]["assumption"], "pilot")
                self.assertEqual(r["witness"], dict(calm=True, pilot=False, eligible=False))
                self.assertEqual(run_case(source + " Mira is a pilot.")["status"], "stable")

    def test_same_vocabulary_different_scope(self):
        prefix = "Mira is calm. "
        safe = run_case(prefix + "Every pilot is trained. Everyone who is calm is eligible.")
        unsafe = run_case(prefix + "Every pilot who is calm is eligible. Everyone who is calm is trained.")
        self.assertEqual((safe["status"], unsafe["status"]), ("stable", "fragile"))
        self.assertTrue(safe["gaps"])

    def test_faithful_reordered_conjunction(self):
        r = run_case("Mira is a calm pilot. Every pilot that is calm is eligible.",
                     "pilot. calm. calm & pilot => eligible. ? eligible.", used=("s1", "s2", "s3"))
        self.assertEqual((r["status"], r["gaps"]), ("stable", []))

    def test_whole_rule_missing_conflict(self):
        r = run_case("Mira is calm. If Mira is calm, Mira is eligible. No calm person is eligible. "
                     "Mira is a person.")
        self.assertEqual((r["status"], r["after"]), ("fragile", "contradictory"))
        self.assertEqual(r["gaps"][0]["kind"], "missing_rule")
        self.assertEqual(set(r["source_support"]), {"t1", "t2", "t3", "t4"})

    def test_independent_proof(self):
        r = run_case("Mira is calm. All calm pilots are eligible. Mira is licensed. "
                     "If Mira is licensed then she is eligible.",
                     "calm. calm => eligible. licensed. licensed => eligible. ? eligible.")
        self.assertEqual((r["status"], r["after"]), ("stable", "yes"))
        self.assertTrue(r["gaps"][0]["in_proof"])
        self.assertEqual(set(r["source_support"]), {"t3", "t4"})
        self.assertIsNone(r["question"])

    def test_negative_claim(self):
        r = run_case("Mira is calm. No calm pilot is eligible.",
                     "calm. calm => not eligible. ? eligible.", "no")
        self.assertEqual((r["before"], r["after"]), ("no", "unknown"))
        self.assertTrue(r["witness"]["eligible"])

    def test_negated_condition(self):
        r = run_case("Mira is calm. If Mira is calm and not ill, then Mira is eligible.")
        self.assertEqual(r["question"]["assumption"], "not ill")
        self.assertEqual(r["after"], "unknown")

    def test_more_than_one_missing_guard(self):
        r = run_case("Mira is calm. Every pilot who is calm and who is trained is eligible.")
        self.assertEqual(r["after"], "unknown")
        self.assertIsNone(r["question"])

    def test_unknown_becomes_yes(self):
        r = run_case("Mira is calm. Every calm pilot is eligible. Mira is a pilot.",
                     "calm. ? eligible.", "unknown", ())
        self.assertEqual((r["status"], r["after"]), ("fragile", "yes"))

    def test_whole_fact_missing(self):
        r = run_case("Mira is calm. If Mira is calm, she is eligible. Mira is not eligible.")
        self.assertEqual((r["status"], r["after"]), ("fragile", "contradictory"))
        self.assertEqual(r["gaps"][0]["kind"], "missing_fact")

    def test_independent_model_check_first(self):
        r = run_case("Mira is calm.", used=("s2",))
        self.assertEqual(r["status"], "invalid_proof")
        self.assertIsNone(r["after"])

    def test_fail_closed(self):
        for text in ("Mira is calm. Only pilots are eligible.", "Mira is calm. Leo is eligible.",
                     "Mira is calm. Every former pilot is eligible.", "Mira is calm or eligible.",
                     "Mira is calm. Mira may be eligible.", "Mira is calm. Mira is eligible. # context",
                     "Mira is serene. Every pilot is eligible.", "Mira is calm. Unless wet, eligible.",
                     "Mira is calm. Every pilot is eligible. ???."):
            with self.subTest(text=text):
                r = run_case(text)
                self.assertEqual(r["status"], "review")
                self.assertIsNone(r["after"])


if __name__ == "__main__":
    unittest.main()
