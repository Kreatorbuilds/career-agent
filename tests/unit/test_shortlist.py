"""Shortlists show up to 3 roles per band and are never padded."""

import unittest

from tests.support import load, make_role, role_ids


def build(roles):
    return load("match.shortlist").build_shortlist(roles)


class ShortlistTests(unittest.TestCase):
    def test_short_fit_band_is_not_padded_from_stretch(self):
        fit = [make_role("fit-1", fit_score=90.0)]
        stretch = [make_role(f"stretch-{n}", fit_score=79.9) for n in range(5)]

        result = build([*fit, *stretch])

        self.assertEqual(role_ids(result.fit), ["fit-1"])
        self.assertEqual(len(result.stretch), 3)
        self.assertTrue(all(r.startswith("stretch-") for r in role_ids(result.stretch)))

    def test_short_stretch_band_is_not_padded_from_fit_or_hidden(self):
        fit = [make_role(f"fit-{n}", fit_score=90.0) for n in range(5)]
        stretch = [make_role("stretch-1", fit_score=60.0)]
        hidden = [make_role(f"hidden-{n}", fit_score=59.9) for n in range(5)]

        result = build([*fit, *stretch, *hidden])

        self.assertEqual(len(result.fit), 3)
        self.assertEqual(role_ids(result.stretch), ["stretch-1"])

    def test_empty_bands_stay_empty(self):
        result = build([make_role("hidden-1", fit_score=59.9)])

        self.assertEqual(list(result.fit), [])
        self.assertEqual(list(result.stretch), [])

    def test_internal_roles_use_their_own_unlimited_section(self):
        internal = [make_role(f"internal-{n}", is_internal=True) for n in range(7)]

        result = build([*internal, make_role("external-1")])

        self.assertEqual(len(result.internal), 7)
        self.assertEqual(role_ids(result.fit), ["external-1"])

    def test_internal_role_that_fails_a_hard_requirement_is_excluded(self):
        failed = make_role("failed", is_internal=True, hard_requirement_failed=True)
        low_score = make_role("low-score", is_internal=True, fit_score=10.0)

        result = build([failed, low_score])

        self.assertEqual(role_ids(result.internal), ["low-score"])

    def test_fit_band_ranks_mainly_by_fit_score(self):
        strong_fit = make_role("strong-fit", fit_score=95.0, goal_alignment=50.0)
        strong_goal = make_role("strong-goal", fit_score=80.0, goal_alignment=70.0)

        result = build([strong_goal, strong_fit])

        self.assertEqual(role_ids(result.fit), ["strong-fit", "strong-goal"])

    def test_stretch_band_ranks_mainly_by_goal_alignment(self):
        strong_fit = make_role("strong-fit", fit_score=79.0, goal_alignment=50.0)
        strong_goal = make_role("strong-goal", fit_score=60.0, goal_alignment=70.0)

        result = build([strong_fit, strong_goal])

        self.assertEqual(role_ids(result.stretch), ["strong-goal", "strong-fit"])

    def test_ties_give_the_same_order_every_time(self):
        roles = [make_role(role_id) for role_id in ("c", "a", "b")]

        self.assertEqual(role_ids(build(roles).fit), ["a", "b", "c"])
        self.assertEqual(role_ids(build(roles[::-1]).fit), ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
