"""An agent result with no evidence is blocked."""

import unittest

from tests.support import load

MEASURED = {
    "result_claim": "Cut review time from 10 hours to 4 hours a week",
    "result_kind": "measured",
    "result_baseline": "10 hours a week",
    "result_method": "Compared four weeks of synthetic time logs",
    "result_evidence": "evidence/synthetic-time-log.csv",
}


class EvidenceTests(unittest.TestCase):
    def assert_blocked(self, reason, **changes):
        evidence = load("safety.evidence")
        with self.assertRaises(evidence.UnsupportedClaim) as caught:
            evidence.supported_result({**MEASURED, **changes})
        self.assertIn(reason, str(caught.exception))

    def test_result_with_evidence_is_allowed(self):
        self.assertEqual(
            load("safety.evidence").supported_result(MEASURED), MEASURED["result_claim"]
        )

    def test_result_without_evidence_is_blocked(self):
        for missing in (None, "", "   ", "none", "TBD", "n/a"):
            with self.subTest(evidence=missing):
                self.assert_blocked("evidence", result_evidence=missing)

    def test_measured_result_needs_a_baseline_and_method(self):
        self.assert_blocked("baseline", result_baseline=None)
        self.assert_blocked("measured", result_method=None)

    def test_measured_result_needs_a_number(self):
        self.assert_blocked("number", result_claim="Cut review time a lot")

    def test_change_without_a_number_still_needs_evidence(self):
        change = {
            "result_kind": "change",
            "result_claim": "Replaced a manual check",
            "result_baseline": None,
            "result_method": None,
        }
        self.assertEqual(
            load("safety.evidence").supported_result({**MEASURED, **change}),
            "Replaced a manual check",
        )
        self.assert_blocked("evidence", **{**change, "result_evidence": None})

    def test_number_cannot_be_passed_off_as_a_change(self):
        self.assert_blocked("number", result_kind="change")

    def test_estimate_needs_approval_and_is_labeled(self):
        self.assert_blocked("approve", result_kind="estimate", estimate_approved=0)
        text = load("safety.evidence").supported_result(
            {**MEASURED, "result_kind": "estimate", "estimate_approved": 1}
        )
        self.assertTrue(text.endswith("(estimate)"))

    def test_no_result_yet_is_not_an_error(self):
        self.assertIsNone(load("safety.evidence").supported_result({"result_claim": None}))


if __name__ == "__main__":
    unittest.main()
