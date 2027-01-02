"""The career command. The owner runs this in Terminal, outside Claude."""

import os
import readline  # noqa: F401  (lets the owner edit an answer with the arrow keys)
import sqlite3
import sys
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from career_agent.db.career import FIELDS
from career_agent.db.database import Database
from career_agent.db.files import secure_folder
from career_agent.ingest.review import run_import
from career_agent.interview.changes import run_add, run_edit
from career_agent.interview.check_ins import run_check_in
from career_agent.interview.topics import run_interview, run_topic
from career_agent.paths import (
    UnsafeDataLocation,
    VolumeNotEncrypted,
    VolumeNotMounted,
    data_dir,
    private_database_path,
)

# Set by Claude Code and by automated jobs, which record what is typed and shown.
RECORDED_ENVIRONMENTS = ("CLAUDECODE", "CI")
PRACTICE_DOCUMENTS = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic" / "documents"
)

app = typer.Typer(
    help="Your private career records.", no_args_is_help=True, add_completion=False,
    pretty_exceptions_enable=False,
)  # fmt: skip
Practice = Annotated[bool, typer.Option("--practice", help="Try it out. Nothing is saved.")]
Program = Callable[[Database, Path], None]


class TopicName(StrEnum):
    direction = "direction"
    pay = "pay"
    strengths = "strengths"
    leadership = "leadership"
    agents = "agents"
    deal_breakers = "deal-breakers"
    boundaries = "boundaries"


class CheckInKind(StrEnum):
    weekly = "weekly"
    monthly = "monthly"
    quarterly = "quarterly"


def _in_owner_terminal() -> bool:
    recorded = any(os.environ.get(name) for name in RECORDED_ENVIRONMENTS)
    return sys.stdin.isatty() and sys.stdout.isatty() and not recorded


def _read(prompt: str) -> str:
    """Print the question first. The macOS line editor scrambles a prompt with several lines."""
    question, _, marker = prompt.rpartition("\n")
    typer.echo(question)
    return input(marker)


def _fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(1)


def _open(practice: bool) -> tuple[Database, Path]:
    """Return the database and the documents folder beside it."""
    if practice:
        return Database(":memory:"), PRACTICE_DOCUMENTS
    if not _in_owner_terminal():
        raise _fail("Run this yourself in the Terminal app, or add --practice.")
    try:
        path = private_database_path(data_dir())
        documents = path.parent / "documents"
        secure_folder(documents)
        return Database(path), documents
    except (
        UnsafeDataLocation,
        VolumeNotMounted,
        VolumeNotEncrypted,
        OSError,
        sqlite3.Error,
    ) as error:
        raise _fail(f"Could not open the private database. {error}") from None


def _run(program: Program, practice: bool) -> None:
    database, documents = _open(practice)
    if practice:
        typer.echo("PRACTICE MODE: use made-up answers. Everything is discarded when you finish.")
    try:
        program(database, documents)
    except KeyboardInterrupt:
        typer.echo("\nStopped.")
    except sqlite3.Error as error:
        raise _fail(f"Could not save the last answer. {error}") from None
    finally:
        database.close()
    typer.echo("Practice answers discarded." if practice else "Saved on the private volume.")


@app.command("interview")
def interview(
    topic: Annotated[TopicName | None, typer.Option(help="Run one group of questions.")] = None,
    practice: Practice = False,
) -> None:
    """Answer the interview questions. Run it again to continue."""

    def program(database: Database, _documents: Path) -> None:
        if topic:
            run_topic(database, topic.value, _read, typer.echo)
        else:
            run_interview(database, _read, typer.echo)

    _run(program, practice)


@app.command("check-in")
def check_in(kind: CheckInKind, practice: Practice = False) -> None:
    """Record what is new: weekly, monthly, or quarterly."""
    _run(lambda database, _: run_check_in(database, kind.value, _read, typer.echo), practice)


@app.command("import")
def import_documents(practice: Practice = False) -> None:
    """Import files from the documents folder on the private volume, and review them."""

    def program(database: Database, documents: Path) -> None:
        # Practice reads only the made-up files that come with the project.
        run_import(database, documents, _read, typer.echo, confined=not practice)

    _run(program, practice)


def _add_practice_records(database: Database) -> None:
    role = {"title": "Risk Manager", "employer": "Sample Financial"}
    role_id = database.add_record("roles", role, said="Synthetic role")
    database.add_achievement("Ran a synthetic review", role_id=role_id, said="Synthetic")


@app.command("add")
def add(practice: Practice = False) -> None:
    """Add one thing at any time, such as a project, skill, or training."""

    def program(database: Database, _documents: Path) -> None:
        if practice:
            _add_practice_records(database)
        run_add(database, _read, typer.echo)

    _run(program, practice)


@app.command("edit")
def edit(practice: Practice = False) -> None:
    """Correct or remove something you saved."""

    def program(database: Database, _documents: Path) -> None:
        if practice:
            _add_practice_records(database)
        run_edit(database, _read, typer.echo)

    _run(program, practice)


def _show_status(database: Database) -> None:
    for table in FIELDS:
        labels = [row["claim_label"] for row in database.records(table)]
        counts = ", ".join(f"{labels.count(name)} {name}" for name in dict.fromkeys(labels))
        typer.echo(f"{table.replace('_', ' ')}: {counts or 'none'}")
    typer.echo(f"AI agents: {len(database.agents())}")
    typer.echo(f"documents: {len(database.documents())}")
    typer.echo(f"suggestions waiting for review: {len(database.waiting())}")
    mentions = database.confidential_mentions()
    typer.echo(f"confidential names: {len(database.terms())}, found in {len(mentions)} places")
    for mention in mentions:
        place = str(mention["place"]).replace("_", " ")
        typer.echo(f"  {mention['term']}: {place} {mention['id'] or ''} ({mention['field']})")


@app.command("status")
def status(practice: Practice = False) -> None:
    """Show how many records there are, and where confidential names appear."""
    _run(lambda database, _: _show_status(database), practice)


def main(arguments: Sequence[str] | None = None) -> int:
    try:
        app(args=list(arguments) if arguments is not None else None, prog_name="career")
    except SystemExit as finished:
        return finished.code if isinstance(finished.code, int) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
