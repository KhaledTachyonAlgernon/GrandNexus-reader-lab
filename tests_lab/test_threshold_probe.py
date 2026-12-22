"""Public boundary and retraction controls for the offline 2025 bridge."""
import copy
import json
import logging
from pathlib import Path
import subprocess
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import threshold_probe as probe  # noqa: E402

TEXT = "If the load is at least 3 + 5, the gate is open."


class ThresholdControls(unittest.TestCase):
    def test_all_boundaries(self):
        for phrase, expected in (("at least", [False, True, True]), ("more than", [False, False, True]),
                                 ("at most", [True, True, False]), ("less than", [True, False, False]),
                                 ("exactly", [False, True, False])):
            for expression in ("8", "3 + 5", "10 - 2", "2 * 4"):
                rule = TEXT.replace("at least", phrase).replace("3 + 5", expression)
                for arm in ("plain", "legacy"):
                    with self.subTest(phrase=phrase, expression=expression, arm=arm):
                        session = probe.Session(rule, arm)
                        states = [session.observe(str(n), n) for n in (7, 8, 9)]
                        self.assertEqual([s["condition"] for s in states], expected)
                        self.assertEqual([s["answer"] for s in states],
                                         ["yes" if t else "unknown" for t in expected])

    def test_replay_does_not_restore_stale_proof(self):
        history = [("a", 9), ("b", 7), ("c", 9)]
        first, second, third = probe.replay(TEXT, history)
        self.assertEqual([s["sources"] for s in (first, second, third)],
                         [["rule", "a"], [], ["rule", "c"]])
        self.assertFalse(probe.verify(TEXT, history, first))
        self.assertTrue(probe.verify(TEXT, history, third))
        self.assertFalse(probe.verify(TEXT, history[:2], third))
        self.assertTrue(probe.verify(TEXT, history[:2], second))
        self.assertTrue(probe.verify(TEXT, json.loads(json.dumps(history)), third))

    def test_same_value_new_source(self):
        first, second = probe.replay(TEXT, [("old", 8), ("new", 8)])
        self.assertEqual(second["sources"], ["rule", "new"])
        self.assertEqual(first["packet"], second["packet"])
        self.assertNotEqual(first["measurement"], second["measurement"])

    def test_changed_rule_invalidates_packet(self):
        events = [("a", 8)]
        proof = probe.replay(TEXT, events)[0]
        strict = TEXT.replace("at least", "more than")
        self.assertFalse(probe.verify(strict, events, proof))
        self.assertEqual(probe.replay(strict, events)[0]["answer"], "unknown")

    def test_changed_packet_or_citation_rejected(self):
        events = [("a", 9)]
        original = probe.replay(TEXT, events)[0]
        for field in ("sources", "packet", "measurement", "comparison"):
            broken = copy.deepcopy(original)
            broken[field] = None
            self.assertFalse(probe.verify(TEXT, events, broken))

    def test_unsupported_text_never_reaches_parser(self):
        from unittest.mock import patch
        with patch.object(probe.sp.SymbolicParser, "parse", side_effect=AssertionError):
            for source in (TEXT.replace("If", "Only if"), TEXT.replace("If", "Unless"),
                           TEXT.replace("3 + 5", "five"), TEXT.replace("3 + 5", "5 / 2"),
                           TEXT.replace("3 + 5", "1 + 1 + 6"), TEXT + " Except at night.",
                           TEXT.replace("is open", "is not open")):
                out = probe.probe(dict(rule=source, before=5, after=10))
                self.assertTrue(all(v == [probe.abstain(), probe.abstain()] for v in out.values()))

    def test_missing_and_invalid_readings(self):
        session = probe.Session(TEXT, "legacy")
        for value in (True, "9", 10.1, -3, 1000, None):
            with self.assertRaises(ValueError):
                session.observe("attempt", value)
        session.observe("good", 8)
        with self.assertRaises(ValueError):
            session.observe("good", 9)

    def test_cli_contract(self):
        data = (json.dumps(dict(rule=TEXT, before=9, after=0)) + "\n").encode()
        proc = subprocess.run([sys.executable, "-B", str(TOOLS / "threshold_probe.py"), "--jsonl"],
                              input=data, capture_output=True, check=True, timeout=90)
        result = json.loads(proc.stdout)
        self.assertEqual(set(result), set(probe.ARMS))
        self.assertEqual(result["plain"], result["legacy"])
        self.assertEqual(result["legacy"], [
            dict(condition=True, sources=["rule", "before"], answer="yes"),
            dict(condition=False, sources=[], answer="unknown")])


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    unittest.main()
