"""The owner reviews each suggestion before it becomes a career record."""

import shutil
import sqlite3
from pathlib import Path
from unittest import mock

import pytest

from career_agent.db.database import Database
from career_agent.ingest.review import run_import

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic" / "documents"


@pytest.fixture
def database():
    opened = Database(":memory:")
    yield opened
    opened.close()


@pytest.fixture
def folder(tmp_path):
    return tmp_path


class Owner:
    """Answers by matching part of the prompt. An unexpected prompt stops the import."""

    def __init__(self, database, folder):
        self.database, self.folder = database, folder
        self.written, self.asked = [], []

    def run(self, *rules):
        remaining = list(rules)

        def read(prompt):
            self.asked.append(prompt)
            for index, (part, answers) in enumerate(remaining):
                if part in prompt:
                    if isinstance(answers, str):
                        return answers
                    if answers:
                        remaining[index] = (part, answers[1:])
                        return answers[0]
            return "stop"

        run_import(self.database, self.folder, read, self.written.append, confined=False)
        return "\n".join(self.written)


@pytest.fixture
def owner(database, folder):
    return Owner(database, folder)


KIND = ("What is this document?", "resume")
OWNER = ("Have you checked", "yes")
KEEP = ("Keep this?", "yes")
DEFAULTS = ("[", "")
NO_EXTRA = ("gave no suggestion", "no")
ALL = (KIND, OWNER, NO_EXTRA, KEEP, ("What is this agent called?", "Policy Finder"), DEFAULTS,
       ("Press Return", ""), ("", "skip"))  # fmt: skip


def write(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")


def test_whole_resume_becomes_records_with_evidence(owner, database, folder):
    shutil.copy(SAMPLES / "resume.md", folder)
    owner.run(*ALL)
    roles = {role["id"]: role for role in database.records("roles")}
    assert [role["employer"] for role in roles.values()] == [
        "Placeholder Health", "Sample Financial", "Example Mutual",
    ]  # fmt: skip
    assert all(role["claim_label"] == "VERIFIED" for role in roles.values())
    achievements = database.achievements()
    assert len(achievements) == 5
    for record in achievements:
        assert record["claim_label"] == "VERIFIED"
        assert any(row["quote"] for row in database.evidence("achievements", record["id"]))
    late = next(row for row in achievements if "late reviews" in row["statement"])
    assert roles[late["role_id"]]["employer"] == "Example Mutual"
    assert [row["name"] for row in database.records("skills")] == [
        "Control testing", "Policy writing", "AI governance",
    ]  # fmt: skip
    assert database.records("trainings_delivered")[0]["format"] == "YouTube series"
    assert database.agents()[0]["stage"] == "pilot"


@pytest.mark.parametrize(("typed", "end"), [("", None), ("present", None), ("2023-01", "2023-01")])
def test_current_role_can_be_accepted_with_return(owner, database, folder, typed, end):
    write(folder, "a.md", "Experience\nRisk Lead, Example Mutual, 2022-04 to present\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, ("End date", typed), DEFAULTS)
    assert "[present]" in owner.asked[-1]
    assert database.records("roles")[0]["end_date"] == end


def test_import_can_stop_and_resume(owner, database, folder):
    write(folder, "a.md", "- Led a team of 4\n- Cut costs by 5%\n- Wrote a guide\n")
    owner.run(KIND, OWNER, ("Keep this?", ["yes"]))
    assert len(database.achievements()) == 1
    owner.run(NO_EXTRA, KEEP)
    assert [row["statement"] for row in database.achievements()] == [
        "Led a team of 4", "Cut costs by 5%", "Wrote a guide",
    ]  # fmt: skip
    assert sum("What is this document?" in prompt for prompt in owner.asked) == 1


def test_edited_statement_is_labeled_stated(owner, database, folder):
    write(folder, "a.md", "- Helped cut costs by 5%\n")
    edit = (("Keep this?", "edit"), ("wording", "Cut costs by 9%"))
    output = owner.run(KIND, OWNER, NO_EXTRA, *edit)
    assert database.achievements()[0]["claim_label"] == "STATED"
    assert "STATED" in output


def test_unchecked_document_gives_stated_records_until_it_is_checked(owner, database, folder):
    write(folder, "a.md", "- Cut costs by 5%\n- Led a team\n")
    edit = ("Keep this?", ["yes", "edit"])
    owner.run(KIND, ("Have you checked", "not yet"), NO_EXTRA, edit, ("wording", "Led two teams"))
    assert [row["claim_label"] for row in database.achievements()] == ["STATED", "STATED"]

    owner.run(("Have you checked", "not yet"))
    assert database.achievements()[0]["claim_label"] == "STATED"
    owner.run(OWNER)
    assert [row["claim_label"] for row in database.achievements()] == ["VERIFIED", "STATED"]
    owner.asked.clear()
    owner.run()
    assert owner.asked == []


def test_repeated_achievement_is_grouped_with_the_first(owner, database, folder):
    write(folder, "a.md", "- Cut costs by 5% across two teams\n")
    write(folder, "b.md", "* Cut costs by 5% across two teams.\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    (record,) = database.achievements()
    assert len([r for r in database.evidence("achievements", record["id"]) if r["quote"]]) == 2


def test_different_numbers_are_flagged(owner, database, folder):
    write(folder, "a.md", "- Cut costs by 5% across two teams\n")
    write(folder, "b.md", "- Cut costs by 15% across two teams\n")
    output = owner.run(KIND, OWNER, NO_EXTRA, KEEP, ("Is it the same?", "different"))
    assert "numbers do not match" in output
    assert len(database.achievements()) == 2


def test_different_role_dates_are_flagged(owner, database, folder):
    write(folder, "a.md", "Experience\nRisk Lead, Example Mutual, 2015-02 to 2018-06\n")
    write(folder, "b.md", "Experience\nRisk Lead, Example Mutual, 2015-02 to 2019-06\n")
    output = owner.run(KIND, OWNER, NO_EXTRA, KEEP, ("Which is right?", "saved dates"), DEFAULTS)
    assert "dates do not match" in output
    assert len(database.records("roles")) == 1


def test_back_removes_the_last_record(owner, database, folder):
    write(folder, "a.md", "- Led a team of 4\n- Cut costs by 5%\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Keep this?", ["yes", "back", "no", "yes"]))
    assert [row["statement"] for row in database.achievements()] == ["Cut costs by 5%"]


def test_bad_file_is_reported_and_the_rest_continue(owner, database, folder):
    write(folder, "a.pdf", "not a pdf")
    write(folder, "b.md", "- Led a team of 4\n")
    output = owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    assert "a.pdf was not imported" in output
    assert len(database.achievements()) == 1


def test_unsuggested_lines_can_be_seen(owner, folder):
    write(folder, "a.md", "- Led a team of 4\nA plain sentence\n")
    output = owner.run(KIND, OWNER, ("gave no suggestion", "yes"), KEEP)
    assert "A plain sentence" in output


def test_empty_folder_is_explained(owner):
    assert "No documents" in owner.run()


@pytest.mark.parametrize(("went_live", "stage"), [("yes", "live"), ("no", "pilot")])
def test_live_agent_is_questioned_when_a_document_says_pilot(
    owner, database, folder, went_live, stage
):
    agent_id = database.add_agent("Policy Finder")
    database.save_answer(agent_id, "stage", "live")
    write(folder, "a.md", "- Ran a pilot of an AI agent that finds policy sections\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, ("this agent called", "policy finder"),
              ("Did it go live later?", went_live))  # fmt: skip
    assert database.agent(agent_id)["stage"] == stage


def test_updated_resume_asks_only_about_what_changed(owner, database, folder):
    shutil.copy(SAMPLES / "resume.md", folder)
    owner.run(*ALL)
    before = {table: len(database.records(table)) for table in ("roles", "achievements", "skills")}
    text = (SAMPLES / "resume.md").read_text(encoding="utf-8")
    text = text.replace("- Built a control", "- Wrote a guide\n- Built a control")
    write(folder, "new.md", text)
    owner.asked.clear()
    output = owner.run(*ALL)
    assert sum("Keep this?" in prompt for prompt in owner.asked) == 1
    assert "already reviewed" in output
    after = {table: len(database.records(table)) for table in before}
    assert after == {**before, "achievements": before["achievements"] + 1}


def test_rejected_item_is_not_offered_again(owner, database, folder):
    write(folder, "a.md", "- Led a team of 4\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Keep this?", "no"))
    write(folder, "b.md", "* Led a team of 4.\n")
    owner.asked.clear()
    owner.run(KIND, OWNER, NO_EXTRA)
    assert not any("Keep this?" in prompt for prompt in owner.asked)
    assert database.achievements() == []


def test_same_words_in_another_job_are_asked_about(owner, database, folder):
    first = "Risk Lead, Example Mutual, 2015 to 2018\n- Trained analysts\n"
    second = "Risk Lead, Sample Financial, 2018 to 2020\n- Trained analysts\n"
    write(folder, "a.md", f"Experience\n{first}{second}")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, DEFAULTS)
    assert len({row["role_id"] for row in database.achievements()}) == 2


def test_back_also_reopens_repeats_of_the_removed_record(owner, database, folder):
    write(folder, "a.md", "- Led a team in audit\n- led a team in audit.\n- Wrote a guide\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Keep this?", ["yes", "back", "no", "no"]))
    assert database.achievements() == []
    assert database.waiting() == []


def test_no_removes_live_even_after_an_earlier_yes(owner, database, folder):
    agent_id = database.add_agent("Policy Finder")
    database.save_answer(agent_id, "stage", "live")
    write(folder, "a.md", "- Ran a pilot of an AI agent that finds policy sections\n")
    called = ("this agent called", "policy finder")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, called, ("Did it go live later?", "yes"))
    assert database.agent(agent_id)["stage"] == "live"
    write(folder, "b.md", "- Showed leaders the pilot chatbot during quarterly planning\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, called, ("Did it go live later?", "no"))
    assert database.agent(agent_id)["stage"] == "pilot"
    with pytest.raises(sqlite3.IntegrityError, match="pilot"):
        database.save_answer(agent_id, "stage", "live")


def test_stopping_at_the_last_question_saves_nothing(owner, database, folder):
    agent_id = database.add_agent("Policy Finder")
    database.save_answer(agent_id, "stage", "live")
    write(folder, "a.md", "- Ran a pilot of an AI agent that finds policy sections\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, ("this agent called", "policy finder"))
    assert database.evidence("agents", agent_id) == []
    assert len(database.waiting()) == 1


def test_crash_while_saving_leaves_no_half_saved_suggestion(owner, database, folder, monkeypatch):
    write(folder, "a.md", "- Led a team of 4\n")
    with monkeypatch.context() as patch:
        patch.setattr(database, "close_candidate", mock.Mock(side_effect=KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    assert database.achievements() == []
    owner.run(KEEP)
    assert len(database.achievements()) == 1


def test_removed_job_is_never_confused_with_a_later_one(owner, database, folder):
    job = "Experience\nRisk Lead, Example Mutual, 2015 to 2018\n"
    write(folder, "a.md", job)
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, DEFAULTS)
    (removed,) = database.records("roles")
    database.remove_record("roles", removed["id"])
    other = database.add_record("roles", {"title": "Chef", "employer": "Sample Cafe"}, said="x")

    write(folder, "b.md", f"{job}- Trained analysts\n")
    owner.asked.clear()
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, DEFAULTS)
    assert sum("Keep this?" in prompt for prompt in owner.asked) == 2
    (record,) = database.achievements()
    assert record["role_id"] != other
    assert database.record("roles", record["role_id"])["employer"] == "Example Mutual"
    assert database.evidence("roles", other)[0]["quote"] is None


def test_back_works_when_a_skill_is_listed_twice(owner, database, folder):
    write(folder, "a.md", "Skills\nSQL, sql, Python\nProjects\n- Led a team of 4\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Press Return", ""), ("Keep this?", ["yes", "back", "yes"]))
    assert [row["name"] for row in database.records("skills")] == ["SQL", "Python"]


def test_edited_record_is_not_given_its_old_wording_again(owner, database, folder):
    write(folder, "a.md", "- Led 12 audits\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    (record,) = database.achievements()
    database.update_record("achievements", record["id"], {"statement": "Managed vendor reviews"})

    write(folder, "b.md", "* Led 12 audits.\n")
    owner.asked.clear()
    owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    assert sum("Keep this?" in prompt for prompt in owner.asked) == 1
    assert [row["statement"] for row in database.achievements()] == [
        "Managed vendor reviews", "Led 12 audits.",
    ]  # fmt: skip

    write(folder, "c.md", "1. Led 12 audits\n")
    owner.asked.clear()
    owner.run(KIND, OWNER, NO_EXTRA)
    assert not any("Keep this?" in prompt for prompt in owner.asked)


def test_edit_without_a_change_does_not_ask_again(owner, database, folder):
    write(folder, "a.md", "- Led 12 audits\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP)
    (record,) = database.achievements()
    database.update_record("achievements", record["id"], {"statement": "Led 12 audits"})
    write(folder, "b.md", "* Led 12 audits.\n")
    owner.asked.clear()
    owner.run(KIND, OWNER, NO_EXTRA)
    assert not any("Keep this?" in prompt for prompt in owner.asked)


def test_back_reopens_copies_of_a_no(owner, database, folder):
    write(folder, "a.md", "- Led 12 audits\n- led 12 audits.\n- Wrote a guide\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Keep this?", ["no", "back", "yes", "no"]))
    (record,) = database.achievements()
    assert len([r for r in database.evidence("achievements", record["id"]) if r["quote"]]) == 2


def test_back_reopens_copies_linked_to_an_older_record(owner, database, folder):
    database.add_achievement("Led 12 audits", said="Led 12 audits")
    write(folder, "a.md", "- Led 12 audits\n- led 12 audits.\n- Wrote a guide\n")
    owner.run(KIND, OWNER, NO_EXTRA, ("Keep this?", ["yes", "back", "no", "no"]))
    (record,) = database.achievements()
    assert not any(row["quote"] for row in database.evidence("achievements", record["id"]))


def test_back_undoes_everything_a_later_suggestion_saved(owner, database, folder):
    write(folder, "a.md", "Skills\nSQL\nSQL, Python\nProjects\n- Led a team of 4\n")
    keep = ("Keep this?", ["yes", "yes", "back", "back", "yes", "yes", "no"])
    owner.run(KIND, OWNER, NO_EXTRA, ("Press Return", ""), keep)
    assert [row["name"] for row in database.records("skills")] == ["SQL", "Python"]
    assert database.waiting() == []


def test_same_course_in_two_documents_is_saved_once(owner, database, folder):
    write(folder, "a.md", "Courses\nAI Course, Example Org, 1.5 hours\n")
    write(folder, "b.md", "Courses\nAI Course | Example Org | 1.5 hours\n")
    owner.run(KIND, OWNER, NO_EXTRA, KEEP, DEFAULTS, ("", "skip"))
    (record,) = database.records("learning")
    assert (record["hours"], record["claim_label"]) == (1.5, "VERIFIED")


def test_forgotten_document_can_be_imported_again_without_copies(owner, database, folder):
    shutil.copy(SAMPLES / "resume.md", folder)
    owner.run(*ALL)
    tables = ("roles", "achievements", "skills", "education", "certifications",
              "trainings_delivered", "learning")  # fmt: skip
    before = {table: database.records(table) for table in tables}
    database.forget_document(database.documents()[0]["id"])
    assert database.waiting() == []
    labels = {row["claim_label"] for table in tables for row in database.records(table)}
    assert labels == {"STATED"}

    owner.run(*ALL)
    for table, records in before.items():
        after = database.records(table)
        assert [(row["id"], row["claim_label"]) for row in after] == [
            (row["id"], row["claim_label"]) for row in records
        ]
