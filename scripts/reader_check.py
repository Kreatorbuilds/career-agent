"""The steps behind scripts/check_document_reader. Uses made-up files only."""

import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from career_agent.ingest import reader
from career_agent.ingest.documents import DocumentRefused, protection_problem, read_document
from career_agent.ingest.extract import clean
from career_agent.safety import confinement
from tests.documents import pdf_file, simple_word_file

TEXT = "Led a team"
# A tampered package must never run outside the protection, so this check may not load them.
READING_PACKAGES = {"docx", "lxml", "pypdf"}
# Open a file that exists, because macOS answers "no such file" before it blocks or logs anything.
# Then try to save one beside it. The name arrives as input, so no command line contains it.
# Prints how many of the two attempts were blocked.
_ATTEMPT = """
import sys
file, blocked = sys.stdin.read(), 0
for name, mode in ((file, "r"), (file + "-new", "x")):
    try:
        open(name, mode)
    except PermissionError:
        blocked += 1
print(blocked)
"""
_LOG = "/usr/bin/log"
_FIND = ["--style", "compact", "--predicate", 'eventMessage CONTAINS "career-check-"']
_NOT_CHECKED = "could not be checked"


def _reads(file: Path) -> bool:
    try:
        return [line.quote for line in read_document(file).lines] == [TEXT]
    except DocumentRefused as error:
        print(f"  {file.name}: {error}")
        return False


def _stops_at_the_memory_limit(file: Path) -> bool:
    normal, reader.MAX_MEMORY = reader.MAX_MEMORY, 1
    try:
        read_document(file)
    except DocumentRefused as error:
        return "too much memory" in str(error)
    finally:
        reader.MAX_MEMORY = normal
    return False


def _run(command: list[str], text: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        command,
        input=text,
        capture_output=True,
        text=True,
        env={},
        cwd="/",
        check=False,
        timeout=60,
    )


def _log_result(written: str, hidden: str, log: str) -> str:
    """The message that this check wrote must appear. Otherwise the search proves nothing."""
    if hidden in log:
        return "False"
    return "True" if written in log else _NOT_CHECKED


def _attempt(file: Path, *, logging: bool) -> None:
    command = confinement.confined([sys.executable, "-I", "-c", _ATTEMPT])
    if logging:
        command = [part.replace("(with no-log)", "") for part in command]
    if _run(command, str(file)).stdout.strip() != "2":
        raise confinement.ConfinementUnavailable("the attempts were not blocked")


def _log_during(steps: Callable[[], None]) -> str:
    """Return matching log messages, both live and saved, from while the steps ran."""
    with subprocess.Popen(  # noqa: S603
        [_LOG, "stream", "--level", "debug", *_FIND],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env={}, cwd="/",
    ) as live:  # fmt: skip
        try:
            time.sleep(2)  # let the live view start
            steps()
            time.sleep(4)  # the log takes a moment to catch up
        finally:
            live.terminate()
        streamed = live.communicate(timeout=10)[0]
    return streamed + _run([_LOG, "show", "--last", "1m", "--info", "--debug", *_FIND]).stdout


def _stays_out_of_the_log(work: Path) -> str:
    """Search the log for a blocked attempt, after proving that the search finds a test message."""
    written, logged, hidden = (f"career-check-{uuid.uuid4().hex}" for _ in range(3))
    files = [work / logged, work / hidden]

    def steps() -> None:
        _run(["/usr/bin/logger", written])
        _attempt(work / hidden, logging=False)
        _attempt(work / logged, logging=True)

    try:
        for file in files:
            file.touch()
        log = _log_during(steps)
    except (confinement.ConfinementUnavailable, OSError, subprocess.TimeoutExpired) as error:
        print(f"  System log: {type(error).__name__}")
        return _NOT_CHECKED
    finally:
        for file in files:
            file.unlink(missing_ok=True)
            file.with_name(f"{file.name}-new").unlink(missing_ok=True)
    seen = {"test message": written, "attempt with logging on": logged, "real attempt": hidden}
    found = ", ".join(f"{name}: {'yes' if text in log else 'no'}" for name, text in seen.items())
    print(f"  Found in the system log? {found}")
    return _log_result(written, hidden, log)


def _show_details() -> None:
    try:
        command = confinement.confined(
            [sys.executable, "-I", "-c", "import docx, pypdf; print('started')"]
        )
        detail = _run(command)
    except (confinement.ConfinementUnavailable, OSError, subprocess.TimeoutExpired) as error:
        print(f"Details: {error}")
        return
    shown = clean(f"{detail.stdout[-300:]} {detail.stderr[-1500:]}")
    print(f"Details: {detail.returncode} {shown}")


def main(work: Path) -> int:
    contents = {"a.pdf": pdf_file([TEXT]), "a.docx": simple_word_file(TEXT), "a.txt": TEXT.encode()}
    files = [work / name for name in contents]
    for file in files:
        file.write_bytes(contents[file.name])
    problem = protection_problem(work, files)
    results = {
        "Private files, saving, internet, and other programs blocked": str(problem is None),
        "PDF, Word, and text files still readable": str(all([_reads(file) for file in files])),
        "Memory limit works": str(_stops_at_the_memory_limit(work / "a.txt")),
        "Blocked attempts stay out of the system log": _stays_out_of_the_log(work),
        "Reading packages kept inside the protection": str(not READING_PACKAGES & {*sys.modules}),
    }
    for name, result in results.items():
        print(f"{name}: {result}")
    if problem:
        print(f"Reason: {problem}")
    passed = set(results.values()) == {"True"}
    if "False" in results.values():
        _show_details()
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
