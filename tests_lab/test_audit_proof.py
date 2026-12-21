"""Public controls for the ground proof auditor."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_proof import audit, make_packet, statements  # noqa: E402

CASES = "a | b. a => c. b => c. ? c."


class ProofControls(unittest.TestCase):
    def test_auto_case_split(self):
        r = audit({"program": CASES})
        self.assertEqual((r["claim"], r["full"], r["status"]), ("yes", "yes", "insufficient"))
        self.assertEqual(r["support"], ["s1", "s2", "s3"])
        self.assertFalse(r["countermodel"]["c"])
        self.assertTrue(set(r["broken"]).isdisjoint(r["used"]))

    def test_minimal_on_removal(self):
        ids = ["s1", "s2", "s3"]
        for drop in (None, *ids):
            r = audit(dict(program=CASES, claim="yes", used=[i for i in ids if i != drop]))
            self.assertEqual(r["support"], ids)
            self.assertEqual(r["broken"], [drop] if drop else [])
            self.assertEqual(r["status"], "insufficient" if drop else "verified")

    def test_conditional_disjunction(self):
        r = audit(dict(program="p. p => a | b. a => c. b => c. ? c.",
                       claim="yes", used=["s1", "s2", "s3"]))
        self.assertEqual(r["added"], ["s4"])
        self.assertEqual(r["broken"], ["s4"])

    def test_alternate_support_retains_citations(self):
        p = "c. a. a => c. irrelevant. ? c."
        r = audit(dict(program=p, claim="yes", used=["s2", "s3", "s4"]))
        self.assertEqual((r["status"], r["support"]), ("verified", ["s2", "s3"]))

    def test_wrong_against_full(self):
        r = audit(dict(program="not a. ? a.", claim="yes", used=[]))
        self.assertEqual((r["status"], r["full"], r["support"]), ("wrong", "no", ["s1"]))
        self.assertEqual(r["countermodel"], {"a": False})
        self.assertEqual(r["broken"], [])

    def test_signed_goal(self):
        r = audit(dict(program="a. ? not a.", claim="no", used=[]))
        self.assertEqual(r["status"], "insufficient")
        self.assertFalse(r["countermodel"]["a"])

    def test_both_models(self):
        r = audit(dict(program="a | b. ? not a.", claim="unknown", used=[]))
        self.assertEqual([m["a"] for m in r["models"]], [False, True])
        self.assertTrue(all(m["a"] or m["b"] for m in r["models"]))
        self.assertIsNone(r["support"])

    def test_conflict_requires_global_inconsistency(self):
        p = "a | b. not a. not b. q. ? q."
        for claim, expected in [("yes", "wrong"), ("contradictory", "insufficient")]:
            r = audit(dict(program=p, claim=claim, used=["s4"]))
            self.assertEqual((r["status"], r["full"]), (expected, "contradictory"))
            self.assertEqual(r["support"], ["s1", "s2", "s3"])

    def test_formula_queries(self):
        for q, expected in (("a | b", "yes"), ("a & b", "unknown"),
                            ("(a | b) & not c", "yes"), ("not (a | b)", "no"),
                            ("(c & a) | (b & c)", "no"),
                            ("(a & b) | not (a & b)", "yes")):
            r = audit(dict(program=f"a | b. not c. ? {q}.", claim=expected, used=["s1", "s2"]))
            self.assertEqual((r["full"], r["status"]), (expected, "verified"))
        r = audit(dict(program="a. ? a | b."))
        self.assertEqual((r["status"], r["support"]), ("insufficient", ["s1"]))

    def test_withdraw_preserves_ids_and_original_citations(self):
        item = dict(program="a. b. a => q. b => q. ? q.", claim="yes", used=["s1", "s3"])
        self.assertEqual(audit(item)["status"], "verified")
        r = audit(dict(item, omit=["s1"]))
        self.assertEqual((r["full"], r["status"], r["support"]), ("yes", "insufficient", ["s2", "s4"]))
        self.assertEqual(r["used"], item["used"])
        r = audit(dict(item, omit=["s1", "s2"]))
        self.assertEqual((r["full"], r["status"], len(r["models"])), ("unknown", "wrong", 2))
        self.assertEqual(audit(dict(item, omit=["s9"]))["status"], "unsupported")

    def test_disjunctive_rule_hidden_conflict(self):
        r = audit(dict(program="not a => b | c. not b. not c. a => e. a => not e. ? d."))
        self.assertEqual(r["full"], "contradictory")
        self.assertEqual(len(r["support"]), 5)

    def test_ignored_lines_never_verified(self):
        for prefix in ("```", "#", "  # cannot express ", "    ```nx "):
            r = audit(dict(program=f"a => b.\n{prefix}not b.\na.\n? b."))
            self.assertEqual((r["status"], r["reason"]), ("unsupported", "unread_line 2"))
        self.assertEqual(audit(dict(program="a => b.\nnot b.\na.\n? b."))["full"], "contradictory")

    def test_bind_sources_including_question_position(self):
        p = '? b.\n\na. @ "First. Fact." a => b.'
        r = audit(dict(program=p, claim="yes", used=["s2", "s3"]))
        self.assertEqual(r["status"], "verified")
        self.assertEqual(r["evidence"], {"s2": 'a. @ "First. Fact."', "s3": "a => b."})
        self.assertEqual(statements(p)["s3"], (3, "a => b."))
        other = p.replace("a.", "c.").replace("a =>", "c =>")
        r = audit(dict(program=other, claim="yes", used=["s2", "s3"], expect_sha=r["program_sha256"]))
        self.assertEqual(r["reason"], "program_changed")

    def test_packet_preserves_original_and_recomputes_repair(self):
        p = "a. b. a => q. b => q. ? q."
        for omit in ([], ["s1"], ["s1", "s2"]):
            original = dict(claim="yes", used=["s1", "s3"])
            result = audit(dict(program=p, omit=omit, **original))
            packet = make_packet(p, result)
            self.assertEqual(packet["original"], original)
            self.assertEqual(audit(packet)["status"], "verified")
            for changes in (dict(omit=["s4"]), dict(used=["s3"]), dict(evidence={}),
                            dict(original=dict(claim="no", used=[])), dict(models=[{}]),
                            dict(program=p.replace("a", "c")), dict(packet_sha256="")):
                altered = dict(packet, **changes)
                if altered != packet:
                    self.assertEqual(audit(altered)["status"], "unsupported", changes)

    def test_bad_ids_and_limits(self):
        r = audit(dict(program="a. ? a.", claim="yes", used=["s1", "s9"]))
        self.assertEqual((r["status"], r["missing"]), ("insufficient", ["s9"]))
        for p in ["a(x). ? a(X).", "a. ? a. ? b.", "bad ??",
                  "* a. ? a.", "a(X) => b(X). ? b(t).", "same(a,b). ? p(a).",
                  "a(typical_x). ? a(x).", " ".join(f"p{i}." for i in range(13)) + " ? p0."]:
            with self.subTest(p=p):
                self.assertEqual(audit(dict(program=p))["status"], "unsupported")


if __name__ == "__main__":
    unittest.main()
