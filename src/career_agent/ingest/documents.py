"""Find documents and read them safely.

A separate, confined process reads each file, with limits. Its reply is checked before use.
"""

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from career_agent.ingest.extract import MAX_CHARACTERS, MAX_PAGES, MAX_UNPACKED_BYTES, READERS
from career_agent.ingest.reader import ReaderStopped, run_reader

__all__ = [
    "MAX_PAGES", "MAX_UNPACKED_BYTES", "DocumentRefused", "find_documents", "protection_problem",
    "read_document",
]  # fmt: skip

MAX_BYTES = 10_000_000
_PASSWORD_PROTECTED = b"\xd0\xcf\x11\xe0"  # how Word stores a file that has a password
_STARTS_WITH = {".pdf": b"%PDF-", ".docx": b"PK\x03\x04"}


class DocumentRefused(Exception):
    """The file cannot be imported."""


class ReadLine(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    quote: str = Field(min_length=1, max_length=MAX_CHARACTERS)
    location: str = Field(min_length=1, max_length=100)
    item: bool


class _Reply(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    lines: tuple[ReadLine, ...] = Field(default=(), strict=False)
    refused: str | None = Field(default=None, max_length=200)


@dataclass(frozen=True)
class ReadResult:
    sha256: str
    suffix: str
    lines: tuple[ReadLine, ...]


def find_documents(folder: Path) -> list[Path]:
    """Return every visible file, sorted. Links are listed, so that they can be refused."""
    return sorted(
        Path(parent) / name
        for parent, folders, names in os.walk(folder, followlinks=False)
        for name in names
        if not name.startswith(".")
        and not any(part.startswith(".") for part in Path(parent).relative_to(folder).parts)
    )


def _read_bytes(path: Path) -> bytes:
    """Read the file once, so the text and its fingerprint always come from the same content."""
    if path.is_symlink():
        raise DocumentRefused("it is a link to another file")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as file:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise DocumentRefused("it is not a regular file")
            content = file.read(MAX_BYTES + 1)
    except OSError as error:
        raise DocumentRefused(f"it could not be opened ({error.strerror})") from None
    if len(content) > MAX_BYTES:
        raise DocumentRefused(f"it is too large. The limit is {MAX_BYTES // 1_000_000} MB")
    return content


def _check_type(content: bytes, suffix: str) -> None:
    if suffix not in READERS:
        raise DocumentRefused("this type is not supported. Use PDF, DOCX, TXT, or MD")
    if suffix == ".docx" and content.startswith(_PASSWORD_PROTECTED):
        raise DocumentRefused("it is protected by a password or is an older Word file")
    if not content.startswith(_STARTS_WITH.get(suffix, b"")):
        raise DocumentRefused(f"its content does not match its {suffix} name")


def protection_problem(folder: Path) -> str | None:
    """Try to reach private things from a confined reader. Return None only if all are blocked."""
    arguments = ["career_agent.ingest.probe", str(folder), str(Path.home())]
    try:
        reached = json.loads(run_reader(arguments, b"", confined=True))
    except ReaderStopped as error:
        return str(error)
    except ValueError:
        return "the check gave no clear answer"
    if reached == []:
        return None
    names = reached if isinstance(reached, list) else ["unknown"]
    return f"the reader could still reach: {', '.join(map(str, names))}"


def _run_reader(content: bytes, suffix: str, *, confined: bool) -> _Reply:
    arguments = ["career_agent.ingest.extract", suffix]
    try:
        return _Reply.model_validate_json(run_reader(arguments, content, confined=confined))
    except ReaderStopped as error:
        raise DocumentRefused(str(error)) from None
    except ValidationError:
        raise DocumentRefused("it could not be read") from None


def read_document(path: Path, *, confined: bool = True) -> ReadResult:
    """Only practice and tests, which use made-up files, may read a file unconfined."""
    suffix = path.suffix.lower()
    content = _read_bytes(path)
    _check_type(content, suffix)
    reply = _run_reader(content, suffix, confined=confined)
    if reply.refused or not reply.lines:
        raise DocumentRefused(reply.refused or "it could not be read")
    return ReadResult(hashlib.sha256(content).hexdigest(), suffix, reply.lines)
