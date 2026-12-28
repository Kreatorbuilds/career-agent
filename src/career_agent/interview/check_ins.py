"""Weekly, monthly, and quarterly check-ins. Each one can stop and resume on the same day."""

from career_agent.db.database import Database
from career_agent.interview.ask import Read, Write, ask, ask_yes_or_no, run_until_stopped
from career_agent.interview.forms import fill_form
from career_agent.interview.session import check_in_agents
from career_agent.interview.topics import find_topic, review_topic

HELP = "Press Return if there is nothing to add, or type stop to finish later."
KINDS = ("weekly", "monthly", "quarterly")
# Each question, and whether its answer could be an achievement.
WEEKLY = (
    ("What did you ship or finish this week?", True),
    ("What have you led or taught this week?", True),
    ("Is there any new number? Include what it measures.", True),
)
MONTHLY = (("What new projects started or finished this month?", True),)
QUARTERLY = (
    ("Are you still on the path you want? What should change?", False),
    ("Which recent role scores felt wrong, and why?", False),
)
QUARTERLY_TOPICS = ("direction", "pay", "deal-breakers")


class _CheckIn:
    def __init__(self, database: Database, kind: str, read: Read, write: Write):
        self.database, self.read, self.write = database, read, write
        self.id = database.start_check_in(kind)

    def questions(self, questions: tuple[tuple[str, bool], ...]) -> None:
        answered = {prompt for prompt, _ in self.database.check_in_transcript(self.id)}
        for prompt, may_be_achievement in questions:
            if prompt in answered:
                continue
            answer = ask(self.read, prompt)
            answer = "" if answer.lower() == "skip" else answer
            self.database.add_check_in_answer(self.id, prompt, answer)
            if (
                answer
                and may_be_achievement
                and ask_yes_or_no(self.read, self.write, "Save this as an achievement?")
            ):
                self.database.add_achievement(answer, said=answer)
                self.write("Saved as STATED (your own words).")

    def trainings(self) -> None:
        prompt = "Did you deliver any training to add?"
        while ask_yes_or_no(self.read, self.write, prompt):
            values = fill_form(self.read, self.write, "trainings_delivered", {})
            said = "; ".join(str(value) for value in values.values() if value is not None)
            self.database.add_record("trainings_delivered", values, said=said)
            self.database.add_check_in_answer(self.id, prompt, said)
            prompt = "Is there another training to add?"


def run_check_in(database: Database, kind: str, read: Read, write: Write) -> None:
    if kind not in KINDS:
        raise ValueError(f"Choose from: {', '.join(KINDS)}.")

    def conversation() -> None:
        check_in = _CheckIn(database, kind, read, write)
        if kind == "weekly":
            check_in.questions(WEEKLY)
        elif kind == "monthly":
            check_in.questions(MONTHLY)
            check_in.trainings()
            check_in_agents(database, check_in.id, read, write)
        else:
            for name in QUARTERLY_TOPICS:
                review_topic(database, find_topic(name), read, write)
            check_in.questions(QUARTERLY)
        write("\nThis check-in is complete.")

    write(HELP)
    run_until_stopped(conversation, write)
