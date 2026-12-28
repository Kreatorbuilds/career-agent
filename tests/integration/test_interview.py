"""The interview asks one question at a time and can stop and resume."""

import re
import unittest
from pathlib import Path

from tests.support import load

FULL_AGENT = [
    "employer",
    "Slow synthetic reviews",
    "Sorts synthetic requests",
    "Example platform",
    "built, managed",
    "pilot",
    "2030-01",
    "Cut review time to 4 hours",
    "measured",
    "10 hours",
    "Compared time logs",
    "log.csv",
    "Accuracy first",
    "Unclear requests go to a person",
    "It mislabeled one request",
    "Weekly planning",
    "Error rate, monthly",
    "generalize",
    "The internal system name",
    "Request Sorting Agent",
]


class Session:
    """Feeds scripted answers and records each prompt."""

    def __init__(self, database, answers):
        self.database = database
        self.answers = iter(answers)
        self.prompts = []
        self.output = []

    def read(self, prompt):
        self.prompts.append(prompt)
        try:
            return next(self.answers)
        except StopIteration:
            raise EOFError from None

    def run(self):
        load("interview.topics").run_topic(self.database, "agents", self.read, self.output.append)
        return self


class InterviewTests(unittest.TestCase):
    def setUp(self):
        self.database = load("db.database").Database(":memory:")
        self.addCleanup(self.database.close)

    def session(self, *answers):
        return Session(self.database, answers).run()

    def agent(self, index=0):
        return self.database.agents()[index]

    def test_all_thirteen_questions_match_the_document(self):
        document = " ".join(Path("docs/interview.md").read_text(encoding="utf-8").split())
        questions = load("interview.questions").QUESTIONS
        self.assertEqual(sorted(questions), list(range(1, 14)))
        for number, text in questions.items():
            with self.subTest(number=number):
                self.assertIn(f"{number}. {text}", document)

    def test_complete_interview_fills_the_agent_record(self):
        self.session("Internal Name", "", *FULL_AGENT, "I judge the output")

        agent = self.agent()
        self.assertEqual(agent["owner_role"], '["built", "managed"]')
        self.assertEqual(agent["stage"], "pilot")
        self.assertEqual(agent["public_name"], "Request Sorting Agent")
        self.assertEqual(agent["confidentiality_notes"], "The internal system name")
        self.assertEqual(self.database.overall_answer(), "I judge the output")
        self.assertEqual(
            load("safety.evidence").supported_result(agent), "Cut review time to 4 hours"
        )

    def test_questions_repeat_for_each_agent(self):
        session = self.session("One", "Two", "", *FULL_AGENT, *FULL_AGENT, "Judgment")
        question_two = load("interview.questions").QUESTIONS[2]
        shown = "\n".join([*session.prompts, *map(str, session.output)])
        self.assertEqual(shown.count(question_two), 2)
        self.assertEqual(self.agent(1)["problem"], "Slow synthetic reviews")

    def test_stop_and_resume_continues_at_the_next_question(self):
        self.session("One", "", "employer", "Slow reviews", "stop")
        self.assertEqual(self.database.completed(self.agent()["id"]), {"context", "problem"})

        self.session("Sorts requests", "stop")
        self.assertEqual(self.agent()["what_it_does"], "Sorts requests")

    def test_invalid_choice_is_asked_again(self):
        self.session("One", "", "somewhere", "client", "stop")
        self.assertEqual(self.agent()["context"], "client")

    def test_choices_accept_numbers(self):
        self.session("One", "", "1", "stop")
        self.assertEqual(self.agent()["context"], "employer")

    def test_skip_leaves_a_gap_and_moves_on(self):
        self.session("One", "", "employer", "skip", "Sorts requests", "stop")
        self.assertIsNone(self.agent()["problem"])
        self.assertEqual(self.agent()["what_it_does"], "Sorts requests")

    def test_back_replaces_the_previous_answer(self):
        self.session("One", "", "employer", "Wrong", "back", "Right", "stop")
        self.assertEqual(self.agent()["problem"], "Right")

    def test_no_result_skips_the_result_follow_ups(self):
        answers = [*FULL_AGENT[:7], "skip", *FULL_AGENT[12:]]
        self.session("One", "", *answers, "Judgment")
        self.assertIsNone(load("safety.evidence").supported_result(self.agent()))
        self.assertEqual(self.agent()["confidentiality"], "generalize")
        self.assertEqual(self.database.overall_answer(), "Judgment")

    def test_estimate_asks_for_approval(self):
        self.session("One", "", *FULL_AGENT[:8], "estimate", *FULL_AGENT[9:12], "no", "stop")
        self.assertEqual(self.agent()["estimate_approved"], 0)

    def test_dates_must_be_a_year_or_year_and_month(self):
        self.session("One", "", *FULL_AGENT[:6], "last spring", "2030-13", "2030-04", "stop")
        self.assertEqual(self.agent()["stage_since"], "2030-04")

    def check_in(self, *answers):
        session = Session(self.database, ("", "no", *answers))  # no new project or training
        load("interview.check_ins").run_check_in(
            self.database, "monthly", session.read, session.output.append
        )

    def test_stage_change_keeps_the_existing_result(self):
        self.session("One", "", *FULL_AGENT, "Judgment")
        self.check_in("Now live", "Two", "", "yes", "live", "2030-06", "no", "no", "stop")

        self.assertEqual(self.agent()["stage"], "live")
        self.assertEqual(
            load("safety.evidence").supported_result(self.agent()), "Cut review time to 4 hours"
        )
        self.assertEqual([a["name"] for a in self.database.agents()], ["One", "Two"])
        self.assertTrue(re.match(r"\d{4}-\d\d-\d\d$", self.database.check_ins()[0]["date"]))

    def test_new_result_never_inherits_old_evidence(self):
        self.session("One", "", *FULL_AGENT, "Judgment")
        self.check_in("Better result", "", "no", "yes", "Cut review time to 2 hours", "stop")

        evidence = load("safety.evidence")
        self.assertIsNone(self.agent()["result_evidence"])
        with self.assertRaises(evidence.UnsupportedClaim):
            evidence.supported_result(self.agent())


if __name__ == "__main__":
    unittest.main()
