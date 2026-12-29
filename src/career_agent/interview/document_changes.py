"""Correct a mistake about an imported document."""

from career_agent.db.database import Database
from career_agent.interview.ask import Read, Write, ask_choice, ask_yes_or_no, choose_number

CHECKED, NOT_CHECKED, FORGET, NOTHING = "checked", "not checked", "forget", "nothing"
_ACTIONS = (CHECKED, NOT_CHECKED, FORGET, NOTHING)
_PROMPT = (
    "What do you want to do?\n"
    "checked: you have confirmed that everything in it is true.\n"
    "not checked: it can no longer make a record VERIFIED.\n"
    "forget: import it again, for example because you chose the wrong type."
)


def edit_document(database: Database, read: Read, write: Write) -> None:
    documents = database.documents()
    if not documents:
        write("Nothing is saved there yet.")
        return
    names = [
        f"{row['name']} ({row['kind']}, {CHECKED if row['checked'] else NOT_CHECKED})"
        for row in documents
    ]
    document = documents[choose_number(names, read, write, "Which one?")]
    action = ask_choice(read, write, _PROMPT, _ACTIONS)
    if action == FORGET:
        _forget(database, document["id"], read, write)
    elif action != NOTHING:
        database.mark_checked(document["id"], checked=action == CHECKED)
        write(
            "Its records are now marked VERIFIED where the words match."
            if action == CHECKED
            else "Records that relied only on this document are now STATED."
        )


def _forget(database: Database, document_id: int, read: Read, write: Write) -> None:
    write(
        "Your saved records stay, as your own words. The file stays in your documents folder.\n"
        "The next import asks about the document and its suggestions again."
    )
    if ask_yes_or_no(read, write, "Forget this document?"):
        database.forget_document(document_id)
        write("Forgotten. Run career import to add it again.")
