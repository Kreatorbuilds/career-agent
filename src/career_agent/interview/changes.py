"""Add one record at any time, or correct and remove a saved one."""

from career_agent.db.connection import Record
from career_agent.db.database import Database
from career_agent.ingest.compare import numbers_differ, same_words, similar
from career_agent.interview.ask import (
    Read,
    Write,
    ask,
    ask_choice,
    ask_yes_or_no,
    run_until_stopped,
)
from career_agent.interview.forms import FORMS, MEANING, RECORD_NAMES, Values, fill_form
from career_agent.interview.questions import AGENT_PARTS
from career_agent.interview.session import change_agent
from career_agent.interview.topics import TOPICS, find_topic, review_topic

SAME = "same"
DIFFERENT = "different"
NO_JOB = "no job"


def describe(table: str, record: Record) -> str:
    """Show a record on one line, starting with its main field."""
    if table == "agents":
        return str(record["name"])
    values = [record[field.name] for field in FORMS[table]]
    return ", ".join(str(value) for value in values if value is not None)


def confirm_same(statement: str, saved: str, read: Read, write: Write) -> bool:
    """Ask whether two similar achievements are the same one."""
    if same_words(statement, saved):
        return True
    if not similar(statement, saved):
        return False
    write(f"This looks like a saved achievement: {saved}")
    if numbers_differ(statement, saved):
        write("The numbers do not match. Check which one is right.")
    prompt = "Is it the same? Choose same to keep the saved wording."
    return ask_choice(read, write, prompt, (SAME, DIFFERENT)) == SAME


def _choose(records: list[str], read: Read, write: Write, prompt: str) -> int:
    """Return the position chosen. Numbers are used, because two records can look alike."""
    listed = "\n".join(f"{number}. {name}" for number, name in enumerate(records, 1))
    numbers = tuple(str(number) for number in range(1, len(records) + 1))
    while True:
        text = ask(read, f"{prompt}\n{listed}")
        if text in numbers:
            return int(text) - 1
        write("Please enter a number from the list.")


def _choose_job(database: Database, read: Read, write: Write) -> int | None:
    roles = database.records("roles")
    if not roles:
        return None
    names = [describe("roles", role) for role in roles]
    chosen = _choose([*names, NO_JOB], read, write, "Which job was this part of?")
    return int(roles[chosen]["id"]) if chosen < len(roles) else None


def _is_repeat(database: Database, table: str, values: Values, read: Read, write: Write) -> bool:
    if table == "skills":
        name = str(values["name"]).casefold()
        return any(row["name"].casefold() == name for row in database.records("skills"))
    if table != "achievements":
        return False
    return any(
        confirm_same(str(values["statement"]), row["statement"], read, write)
        for row in database.achievements()
        if None in (row["role_id"], values["role_id"]) or row["role_id"] == values["role_id"]
    )


def _add_one(database: Database, read: Read, write: Write) -> None:
    table = RECORD_NAMES[ask_choice(read, write, "What do you want to add?", tuple(RECORD_NAMES))]
    values = fill_form(read, write, table, {})
    if table == "achievements":
        values = {**values, "role_id": _choose_job(database, read, write)}
    if _is_repeat(database, table, values, read, write):
        write("This is already saved, so nothing was added.")
        return
    said = "; ".join(str(values[field.name]) for field in FORMS[table] if values[field.name])
    record_id = database.add_record(table, values, said=said)
    write(f"Saved as {MEANING[database.record(table, record_id)['claim_label']]}.")


def run_add(database: Database, read: Read, write: Write) -> None:
    def conversation() -> None:
        _add_one(database, read, write)
        while ask_yes_or_no(read, write, "Add something else?"):
            _add_one(database, read, write)

    run_until_stopped(conversation, write)


def _change(database: Database, table: str, record: Record, read: Read, write: Write) -> None:
    if table == "agents":
        part = ask_choice(read, write, "Which part?", tuple(AGENT_PARTS))
        change_agent(database, record["id"], AGENT_PARTS[part], read, write)
        write("Changed.")
        return
    write("Press Return to keep a detail, or type skip to clear it.")
    defaults = {field.name: record[field.name] for field in FORMS[table]}
    values = fill_form(read, write, table, defaults)
    if table == "achievements":
        names = [describe("roles", role) for role in database.records("roles")]
        if names and ask_yes_or_no(read, write, "Change which job it belongs to?"):
            values = {**values, "role_id": _choose_job(database, read, write)}
    database.update_record(table, record["id"], values)
    write(f"Saved as {MEANING[database.record(table, record['id'])['claim_label']]}.")


def _remove(database: Database, table: str, record: Record, read: Read, write: Write) -> None:
    linked = [row for row in database.achievements() if row["role_id"] == record["id"]]
    if table == "roles" and linked:
        noun = "achievement" if len(linked) == 1 else "achievements"
        write(f"This job has {len(linked)} {noun}. They stay, but without a job.")
    if ask_yes_or_no(read, write, "Remove this for good? It cannot be undone."):
        database.remove_record(table, record["id"])
        write("Removed.")


def _edit_record(database: Database, table: str, read: Read, write: Write) -> None:
    records = database.agents() if table == "agents" else database.records(table)
    if not records:
        write("Nothing is saved there yet.")
        return
    record = records[_choose([describe(table, row) for row in records], read, write, "Which one?")]
    for row in database.evidence(table, record["id"]):
        if row["quote"]:
            write(f"From {row['document']}, {row['location']}: {row['quote']}")
    action = ask_choice(read, write, "What do you want to do?", ("change", "remove", "nothing"))
    if action == "change":
        _change(database, table, record, read, write)
    elif action == "remove":
        _remove(database, table, record, read, write)


def run_edit(database: Database, read: Read, write: Write) -> None:
    kinds = (*RECORD_NAMES, "AI agent", "interview answer")

    def conversation() -> None:
        write("Type stop when you are done.")
        while True:
            kind = ask_choice(read, write, "What do you want to edit?", kinds)
            if kind == "interview answer":
                names = tuple(topic.name for topic in TOPICS if topic.questions)
                name = ask_choice(read, write, "Which group of questions?", names)
                review_topic(database, find_topic(name), read, write)
            else:
                _edit_record(database, RECORD_NAMES.get(kind, "agents"), read, write)

    run_until_stopped(conversation, write)
