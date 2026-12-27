"""Internal roles are never submitted, and external applications stop at 5 a week."""

import unittest

from tests.support import NEXT_WEEK, WEEK, load, make_role, role_ids


def queue_with_external(count, **policy):
    submissions = load("submit.queue")
    queue = submissions.SubmissionQueue(policy=submissions.SubmissionPolicy(**policy))
    for number in range(count):
        queue = queue.add(make_role(f"external-{number}"), week=WEEK)
    return queue


class InternalRoleTests(unittest.TestCase):
    def test_internal_role_never_enters_the_queue(self):
        submissions = load("submit.queue")
        queue = queue_with_external(0)

        with self.assertRaises(submissions.InternalRoleRefused):
            queue.add(make_role("internal-1", is_internal=True), week=WEEK)

        self.assertEqual(role_ids(queue.items), [])

    def test_settings_cannot_allow_an_internal_submission(self):
        submissions = load("submit.queue")
        queue = queue_with_external(0, allow_internal_submission=True)

        with self.assertRaises(submissions.InternalRoleRefused):
            queue.add(make_role("internal-1", is_internal=True), week=WEEK)

    def test_internal_roles_marked_applied_do_not_count_toward_the_cap(self):
        queue = queue_with_external(4)
        for number in range(3):
            role = make_role(f"internal-{number}", is_internal=True)
            queue = queue.mark_internal_applied(role, week=WEEK)

        queue = queue.add(make_role("external-fifth"), week=WEEK)

        self.assertEqual(queue.external_count(WEEK), 5)
        self.assertEqual(len(queue.internal_applied), 3)
        self.assertFalse(any(role.is_internal for role in queue.items))

    def test_external_role_cannot_be_recorded_as_internal_to_avoid_the_cap(self):
        with self.assertRaises(ValueError):
            queue_with_external(5).mark_internal_applied(make_role("external-1"), week=WEEK)


class WeeklyCapTests(unittest.TestCase):
    def test_sixth_external_application_is_refused(self):
        submissions = load("submit.queue")
        queue = queue_with_external(5)

        with self.assertRaises(submissions.WeeklyCapReached):
            queue.add(make_role("external-sixth"), week=WEEK)

        self.assertEqual(queue.external_count(WEEK), 5)

    def test_settings_cannot_raise_the_cap_above_five(self):
        submissions = load("submit.queue")
        queue = queue_with_external(5, max_external_applications=50)

        with self.assertRaises(submissions.WeeklyCapReached):
            queue.add(make_role("external-sixth"), week=WEEK)

    def test_a_new_week_starts_a_new_count(self):
        queue = queue_with_external(5).add(make_role("external-next"), week=NEXT_WEEK)

        self.assertEqual(queue.external_count(NEXT_WEEK), 1)


if __name__ == "__main__":
    unittest.main()
