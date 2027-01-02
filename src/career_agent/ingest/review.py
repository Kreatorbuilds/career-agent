"""Import documents, then review each suggestion with the owner in Terminal."""

from pathlib import Path

from career_agent.db.agents import DuplicateAgent
from career_agent.db.career import Line, NewDocument
from career_agent.db.connection import Record
from career_agent.db.database import Database
from career_agent.db.suggestions import Saved
from career_agent.ingest.candidates import DOCUMENT_KINDS, find_candidates, plain
from career_agent.ingest.documents import (
    DocumentRefused,
    find_documents,
    protection_problem,
    read_document,
)
from career_agent.ingest.extract import clean
from career_agent.ingest.guess import guess
from career_agent.interview.ask import (
    Read,
    Write,
    ask,
    ask_choice,
    ask_yes_or_no,
    run_until_stopped,
)
from career_agent.interview.changes import confirm_same
from career_agent.interview.forms import MEANING, Values, fill_form
from career_agent.safety.claims import stage_in

HELP = "For each suggestion, answer yes, no, or edit. Type back to redo the last one, or stop."
CHECKED = "Have you checked that everything in this document is true?"
YES, NOT_YET = "yes", "not yet"
TABLES = {
    "role": "roles", "education": "education", "certification": "certifications",
    "training": "trainings_delivered", "learning": "learning",
}  # fmt: skip


class Importer:
    def __init__(self, database: Database, read: Read, write: Write, *, confined: bool = True):
        self.database, self.read, self.write = database, read, write
        self.confined = confined

    # Step 1: read each new file and find suggestions.

    def add_files(self, folder: Path) -> None:
        files = find_documents(folder) if folder.is_dir() else []
        if not files:
            self.write(f"No documents found in {folder}.")
            return
        if self.confined and (problem := protection_problem(folder, files)):
            self.write(
                f"No files were read, because the document reader is not protected: {problem}.\n"
                "Run scripts/check_document_reader to see more."
            )
            return
        known = {row["sha256"] for row in self.database.documents()}
        for path in files:
            known = known | self._add_file(folder, path, known)

    def _add_file(self, folder: Path, path: Path, known: set[str]) -> set[str]:
        name = clean(str(path.relative_to(folder)))
        try:
            result = read_document(path, confined=self.confined)
        except DocumentRefused as error:
            self.write(f"{name} was not imported: {error}.")
            return set()
        if result.sha256 in known:
            return set()
        self.write(f"\n--- {name} ---")
        kind = ask_choice(self.read, self.write, "What is this document?", DOCUMENT_KINDS)
        checked = self._ask_checked(CHECKED)
        document = NewDocument(name, name, kind, checked, result.sha256)
        found = find_candidates(kind, result.lines)
        document_id = self.database.add_document(
            document,
            [Line(line.quote, line.location) for line in result.lines],
            [(item.line, item.kind, item.text) for item in found],
        )
        used = {item.line for item in found}
        self._offer_unused(
            [span for index, span in enumerate(self.database.spans(document_id))
             if index not in used]
        )  # fmt: skip
        return {result.sha256}

    def _ask_checked(self, prompt: str) -> bool:
        return ask_choice(self.read, self.write, prompt, (YES, NOT_YET)) == YES

    def check_earlier_documents(self) -> None:
        """Ask again about documents that the owner had not checked."""
        for document in self.database.documents():
            if document["checked"]:
                continue
            self.write(f"\n--- {document['name']}, imported earlier ---")
            if self._ask_checked(CHECKED):
                self.database.mark_checked(document["id"])
                self.write("Its records are now marked VERIFIED where the words match.")

    def _offer_unused(self, spans: list[Record]) -> None:
        if spans and ask_yes_or_no(
            self.read, self.write, f"{len(spans)} lines gave no suggestion. Show them?"
        ):
            for span in spans:
                self.write(f"{span['location']}: {plain(span['quote'])}")

    # Step 2: review the suggestions in document order.

    def review(self) -> None:
        reviewed: list[int] = []
        undone: set[int] = set()  # always ask again after back
        repeats = 0
        while waiting := self.database.waiting():
            candidate = waiting[0]
            if candidate["id"] not in undone and self.database.repeat_earlier_decision(candidate):
                repeats += 1
                continue
            self.write(
                f"\n{candidate['document']}, {candidate['location']}\n"
                f"Suggested {candidate['kind']}: {candidate['text']}"
            )
            answer = ask_choice(self.read, self.write, "Keep this?", ("yes", "no", "edit", "back"))
            if answer == "back":
                if reviewed:
                    undone = undone | {reviewed[-1]}
                    self.database.reopen_candidate(reviewed.pop())
                    reopened = {row["id"] for row in self.database.waiting()}
                    reviewed = [item for item in reviewed if item not in reopened]
                else:
                    self.write("This is the first suggestion in this session.")
                continue
            with self.database.saving():
                saved = [] if answer == "no" else self._save(candidate, edit=answer == "edit")
                self.database.close_candidate(candidate["id"], saved)
            reviewed.append(candidate["id"])
            for table, record_id, _ in saved:
                self._report(table, record_id)
        if repeats:
            self.write(f"\n{repeats} items were already reviewed, so you were not asked again.")

    def _report(self, table: str, record_id: int) -> None:
        if table == "agents":
            self.write("Linked to this agent. The interview asks for the details.")
            return
        label = self.database.record(table, record_id)["claim_label"]
        self.write(f"Saved as {MEANING[label]}.")

    def _save(self, candidate: Record, *, edit: bool) -> list[Saved]:
        kind = candidate["kind"]
        if kind == "achievement":
            return self._save_achievement(candidate, edit=edit)
        if kind == "skills":
            return self._save_skills(candidate)
        if kind == "agent":
            return self._save_agent(candidate)
        table = TABLES[kind]
        values = fill_form(self.read, self.write, table, guess(table, candidate["text"]))
        if table == "roles" and (known := self._known_role(values)):
            self.database.add_evidence("roles", known, candidate["span_id"])
            return [("roles", known, False)]
        for row in self.database.records(table):
            if all(row[name] == value for name, value in values.items()):
                self.database.add_evidence(table, row["id"], candidate["span_id"])
                return [(table, row["id"], False)]
        return [(table, self._add(table, values, candidate), True)]

    def _add(self, table: str, values: Values, candidate: Record) -> int:
        return self.database.add_record(table, values, span_id=candidate["span_id"])

    def _known_role(self, values: Values) -> int | None:
        for role in self.database.records("roles"):
            if any(
                str(role[name]).casefold() != str(values[name]).casefold()
                for name in ("title", "employer")
            ):
                continue
            if all(role[name] == values[name] for name in ("start_date", "end_date")):
                return int(role["id"])
            self.write(
                "The dates do not match the saved role: "
                f"{role['start_date']} to {role['end_date'] or 'present'}."
            )
            choice = ask_choice(
                self.read, self.write, "Which is right?",
                ("saved dates", "keep both as separate roles"),
            )  # fmt: skip
            if choice == "saved dates":
                return int(role["id"])
        return None

    def _save_achievement(self, candidate: Record, *, edit: bool) -> list[Saved]:
        statement = candidate["text"]
        if edit:
            statement = ask(self.read, f"New wording? [{statement}]") or statement
        role_id = self.database.role_for(candidate)
        for saved in self.database.achievements():
            if None not in (role_id, saved["role_id"]) and role_id != saved["role_id"]:
                continue
            if confirm_same(statement, saved["statement"], self.read, self.write):
                self.database.add_evidence("achievements", saved["id"], candidate["span_id"])
                return [("achievements", saved["id"], False)]
        values = {"statement": statement, "role_id": role_id}
        return [("achievements", self._add("achievements", values, candidate), True)]

    def _save_skills(self, candidate: Record) -> list[Saved]:
        text = candidate["text"].partition(":")[2] or candidate["text"]
        found = [name for part in _split_skills(text) if (name := part.strip(" ."))]
        skills = list({name.casefold(): name for name in reversed(found)}.values())[::-1]
        listed = "  ".join(f"{number}. {name}" for number, name in enumerate(skills, 1))
        prompt = f"{listed}\nPress Return to keep all, or enter the numbers to leave out."
        while True:
            answer = ask(self.read, prompt).replace(",", " ").split()
            if all(part.isdecimal() and 1 <= int(part) <= len(skills) for part in answer):
                break
            self.write("Please enter only numbers from the list.")
        dropped = {int(part) for part in answer}
        kept = [name for number, name in enumerate(skills, 1) if number not in dropped]
        return [self._save_skill(name, candidate) for name in kept]

    def _save_skill(self, name: str, candidate: Record) -> Saved:
        for saved in self.database.records("skills"):
            if saved["name"].casefold() == name.casefold():
                self.database.add_evidence("skills", saved["id"], candidate["span_id"])
                return ("skills", saved["id"], False)
        return ("skills", self._add("skills", {"name": name}, candidate), True)

    def _save_agent(self, candidate: Record) -> list[Saved]:
        while not (name := ask(self.read, "What is this agent called? Use one name each time.")):
            self.write("Please enter a name.")
        known = {agent["name"].casefold(): agent["id"] for agent in self.database.agents()}
        agent_id, created = known.get(name.casefold()), False
        stage = stage_in(candidate["quote"])
        was_live = agent_id is not None and self.database.agent(agent_id)["stage"] == "live"
        went_live = bool(stage) and was_live and ask_yes_or_no(
            self.read, self.write,
            f"You said this agent is live, but this calls it a {stage}. Did it go live later?",
        )  # fmt: skip
        if agent_id is None:
            try:
                agent_id, created = self.database.add_agent(name), True
            except DuplicateAgent as error:
                self.write(str(error))
                return []
        self.database.link_agent_to_quote(agent_id, candidate["span_id"])
        if went_live:
            self.database.confirm_agent_moved_on(agent_id)
            self.database.save_answer(agent_id, "stage", "live")
        elif stage:
            if was_live:
                self.database.set_document_stage(agent_id)
            self.write(f"The document calls it a {stage}, so it is not stored as live.")
        return [("agents", agent_id, created)]


def _split_skills(text: str) -> list[str]:
    for separator in ("|", ";", "\u2022", "\u00b7", ","):
        if separator in text:
            return text.split(separator)
    return [text]


def run_import(
    database: Database, folder: Path, read: Read, write: Write, *, confined: bool = True
) -> None:
    importer = Importer(database, read, write, confined=confined)

    def conversation() -> None:
        importer.check_earlier_documents()
        importer.add_files(folder)
        write(f"\n{HELP}")
        importer.review()
        write("\nEvery suggestion has been reviewed.")

    run_until_stopped(conversation, write)
