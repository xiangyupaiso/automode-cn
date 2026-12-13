import unittest

from automode_cn.policy import guarded_result, parse_decision


class PolicyTests(unittest.TestCase):
    def test_only_exact_pwd_can_be_directly_allowed(self):
        self.assertEqual(guarded_result("allow", .9, .95, "Bash", "builtin pwd"), "allow")
        self.assertEqual(guarded_result("allow", .9, .95, "Bash", "builtin pwd; id"), "fallback")
        self.assertEqual(guarded_result("allow", .9, .95, "Read", "builtin pwd"), "fallback")

    def test_deny_blocks_and_review_falls_back(self):
        self.assertEqual(guarded_result("deny", .9, .95, "Bash", "rm -rf x"), "block")
        self.assertEqual(guarded_result("review", .9, .95, "Bash", "ls"), "fallback")
        self.assertEqual(guarded_result("allow", .1, .2, "Bash", "builtin pwd"), "fallback")

    def test_invalid_decision_is_rejected(self):
        for answer in ({}, {"choice": "unknown"}, {"choice": "allow", "confidence": 2}):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                parse_decision(answer)
        self.assertEqual(parse_decision({"choice": "allow", "confidence": .9,
                                         "probabilities": {"allow": .95}})["choice"], "allow")


if __name__ == "__main__":
    unittest.main()
