"""Band edges. See docs/rubric.md."""

import unittest

from tests.support import load


class BandEdgeTests(unittest.TestCase):
    def assert_band(self, score, expected_name, **kwargs):
        bands = load("match.bands")
        self.assertIs(bands.classify(score, **kwargs), bands.Band[expected_name])

    def test_59_9_is_hidden(self):
        self.assert_band(59.9, "HIDDEN")

    def test_60_is_stretch(self):
        self.assert_band(60, "STRETCH")

    def test_79_9_is_stretch(self):
        self.assert_band(79.9, "STRETCH")

    def test_80_is_fit(self):
        self.assert_band(80, "FIT")

    def test_scores_are_never_rounded_up_into_a_band(self):
        self.assert_band(59.999, "HIDDEN")
        self.assert_band(79.999, "STRETCH")

    def test_failed_hard_requirement_is_excluded_at_any_score(self):
        self.assert_band(99, "EXCLUDED", hard_requirement_failed=True)

    def test_impossible_scores_are_rejected(self):
        bands = load("match.bands")
        for score in (-1, 100.1, float("nan")):
            with self.subTest(score=score), self.assertRaises(ValueError):
                bands.classify(score)

    def test_seniority_note_starts_at_96(self):
        bands = load("match.bands")
        self.assertFalse(bands.needs_seniority_note(95.9))
        self.assertTrue(bands.needs_seniority_note(96))


if __name__ == "__main__":
    unittest.main()
