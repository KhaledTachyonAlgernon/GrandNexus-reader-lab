"""Public checks for the isolated conclusion register. No private histories."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import conclusion_registry as cr  # noqa: E402

QUESTION = "Is Ada patient?"
FACT = "Ada is a pilot."
RULE = "Every pilot is patient."
RELOAD = {"op": "reload"}


def tell(key, text=FACT):
    return {"op": "tell", "id": key, "text": text}


def drop(key):
    return {"op": "retract", "id": key}


def correct(key, new, text):
    return {"op": "correct", "id": key, "new_id": new, "text": text}


class RegisterControls(unittest.TestCase):
    def setUp(self):
        self.r = cr.Registry([QUESTION])
        self.r.apply(tell("rule", RULE))
        self.r.apply(tell("first"))

    def test_duplicates_and_why(self):
        self.r.apply(tell("second"))
        row, = self.r.apply(drop("first"), explain=True)
        self.assertEqual((row["answer"], row["change"]), ("yes", "support"))
        self.assertEqual(row["previous"]["sources"], ["rule", "first"])
        self.assertEqual((row["lost"], row["gained"]), (["first"], ["second"]))
        self.assertEqual(row["citations"][-1], {"id": "second", "position": 3, "text": FACT})
        self.assertEqual(row["event"], drop("first"))
        self.assertEqual(self.r.apply(RELOAD)[0]["change"], "stable")
        self.assertEqual(self.r.apply(drop("second")),
                         [{"answer": "unknown", "sources": [], "change": "verdict"}])
        self.assertEqual(self.r.apply(RELOAD)[0]["sources"], [])
        self.assertEqual(self.r.apply(tell("third"))[0]["sources"], ["rule", "third"])

    def test_other_order_and_duplicate_rules(self):
        self.r.apply(tell("second"))
        row, = self.r.apply(drop("second"))
        self.assertEqual((row["change"], row["sources"]), ("stable", ["rule", "first"]))
        self.r.apply(tell("copy", RULE))
        self.assertEqual(self.r.apply(drop("rule")),
                         [{"answer": "yes", "sources": ["first", "copy"], "change": "support"}])
        self.assertTrue(self.r.verify(self.r.report()))

    def test_alternative_chain(self):
        self.r.apply(tell("alt", "Every artist is patient."))
        self.r.apply(tell("source", "Ada is an artist."))
        cited = self.r.report()["answers"][0]["sources"]
        first, other = ("rule", ["alt", "source"]) if "rule" in cited else ("alt", ["rule", "first"])
        self.assertEqual(self.r.apply(drop(first)),
                         [{"answer": "yes", "sources": other, "change": "support"}])

    def test_correction_is_one_event(self):
        self.assertEqual(self.r.apply(correct("rule", "negative", "No pilot is patient.")),
                         [{"answer": "no", "sources": ["first", "negative"], "change": "verdict"}])
        self.assertEqual(self.r.apply(RELOAD)[0]["answer"], "no")
        self.assertEqual(self.r.apply(correct("negative", "again", "No pilot is patient."))[0]["change"],
                         "support")

    def test_conflict_elsewhere_is_published(self):
        self.r.apply(tell("p", "Carl is tall."))
        row, = self.r.apply(tell("n", "Carl is not tall."))
        self.assertEqual(row, {"answer": "contradictory", "sources": ["p", "n"], "change": "verdict"})
        self.assertEqual(self.r.apply(drop("first"))[0]["answer"], "contradictory")
        self.assertEqual(self.r.apply(RELOAD)[0]["sources"], ["p", "n"])
        self.assertEqual(self.r.apply(drop("n"))[0]["answer"], "unknown")

    def test_reject_outside_fragment_and_bad_targets(self):
        for question in ("Does Ann live in Lyon?", "Where does Ann live?", "Is Ada not patient?"):
            with self.assertRaises(ValueError):
                cr.Registry([question])
        self.r.apply(drop("first"))
        for e in (tell("first"), drop("first"), drop("missing"), drop(0), tell("x", "Ann lives in Lyon."),
                  correct("rule", "rule", RULE), correct("rule", "new", "Ann lives in Paris."),
                  tell("x", "Ada is calm and blue."), tell("x", "Ada is a pilot. Ann is calm.")):
            before = self.r.dumps()
            with self.subTest(e=e), self.assertRaises(ValueError):
                self.r.apply(e)
            self.assertEqual(before, self.r.dumps())

    def test_one_failed_proof_aborts_entire_edit(self):
        reg = cr.Registry([QUESTION, "Is Ada a pilot?"])
        reg.apply(tell("source"))
        saved = reg.dumps()
        with patch.object(cr, "verdict_support", side_effect=[("unknown", []), ("yes", [0])]):
            with self.assertRaisesRegex(ValueError, "disagree"):
                reg.apply(correct("source", "new", "Ada is calm."))
        self.assertEqual(saved, reg.dumps())
        self.assertTrue(reg.verify(reg.report()))
        self.assertEqual(reg.apply(drop("source"))[1]["answer"], "unknown")

    def test_replay_failure_and_insufficient_proof(self):
        saved = self.r.dumps()
        with patch.object(cr.LivingMemory, "_replay", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                self.r.apply(drop("first"))
        with patch.object(cr, "verdict_support", return_value=("yes", [0])):
            with self.assertRaisesRegex(ValueError, "insufficient"):
                self.r.apply(tell("extra", "Ann is calm."))
        self.assertEqual(saved, self.r.dumps())
        self.assertTrue(self.r.verify(self.r.report()))

    def test_silent_withdrawal_failure(self):
        saved = self.r.dumps()
        staged = cr.isolated_copy(self.r._state.memory)
        with patch.object(cr, "isolated_copy", return_value=staged), patch.object(staged, "_replay"):
            with self.assertRaisesRegex(ValueError, "not applied"):
                self.r.apply(drop("first"))
        self.assertEqual(self.r.dumps(), saved)

    def test_stale_even_when_same_proof_returns(self):
        old = self.r.report()
        self.r.apply(tell("opposite", "Ada is not patient."))
        self.r.apply(drop("opposite"))
        self.assertEqual(self.r.report()["answers"], old["answers"])
        self.assertFalse(self.r.verify(old))
        self.assertTrue(cr.Registry.loads(self.r.dumps()).verify(self.r.report()))
        with self.assertRaises(ValueError):
            cr.Registry.loads(self.r.dumps().replace("pilot", "doctor"))

    def test_cli_and_native_baseline(self):
        case = {"questions": [QUESTION], "events": [tell("rule", RULE), tell("first"),
                tell("second"), drop("first"), RELOAD]}
        cmd = [sys.executable, "-B", str(TOOLS / "conclusion_registry.py"), "--jsonl"]
        result = subprocess.run(cmd, input=json.dumps(case) + "\n", text=True, capture_output=True, check=True)
        obj = json.loads(result.stdout)
        self.assertEqual(obj["states"][-1][0]["answer"], "yes")
        self.assertEqual(obj["baseline"][-1][0]["answer"], "unknown")
        self.assertEqual(obj["states"][:3], obj["baseline"][:3])


if __name__ == "__main__":
    unittest.main()
