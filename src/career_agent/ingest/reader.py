"""Run the document reader in its own process, and stop it if it uses too much of anything."""

import ctypes
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from typing import IO, cast

from career_agent.safety import confinement

TIMEOUT_SECONDS = 30
MAX_MEMORY = 1_000_000_000
MAX_REPLY = 20_000_000
_CHECK_EVERY = 0.05
_FAILED = "it could not be read"
# Where macOS puts the memory in use within the 96 bytes it returns about a process.
_USAGE_BYTES, _MEMORY_AT = 96, 72


class ReaderStopped(Exception):
    """The reader did not finish. The message is safe to show."""


def _memory_in_use(pid: int) -> int:
    """Ask macOS, because it ignores the usual memory limit. Return 0 if it gives no answer."""
    if sys.platform != "darwin":
        return 0
    usage = ctypes.create_string_buffer(_USAGE_BYTES)
    if ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(pid, 0, usage) != 0:
        return 0
    return int.from_bytes(usage.raw[_MEMORY_AT : _MEMORY_AT + 8], sys.byteorder)


def _send(stdin: IO[bytes], content: bytes) -> None:
    with suppress(BrokenPipeError):  # the reader has already stopped
        stdin.write(content)
    with suppress(BrokenPipeError):
        stdin.close()


def _receive(process: subprocess.Popen[bytes], content: bytes, pool: ThreadPoolExecutor) -> bytes:
    stdin, stdout = cast(IO[bytes], process.stdin), cast(IO[bytes], process.stdout)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    pool.submit(_send, stdin, content)
    reply = pool.submit(stdout.read, MAX_REPLY + 1)
    finished = False
    while not finished:
        if time.monotonic() > deadline:
            raise ReaderStopped("it took too long to read")
        if _memory_in_use(process.pid) > MAX_MEMORY:
            raise ReaderStopped("it needs too much memory to read")
        finished = bool(wait([reply], timeout=_CHECK_EVERY).done)
    if len(reply.result()) > MAX_REPLY:
        raise ReaderStopped("it has too much text")
    try:
        code = process.wait(timeout=max(1, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        raise ReaderStopped("it took too long to read") from None
    if code != 0:
        raise ReaderStopped(_FAILED)
    return reply.result()


def run_reader(arguments: list[str], content: bytes, *, confined: bool) -> bytes:
    """Give the content to a module of this program, and return its reply."""
    command = [sys.executable, "-I", "-m", *arguments]
    try:
        process = subprocess.Popen(  # noqa: S603
            confinement.confined(command) if confined else command,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={}, cwd="/",
        )  # fmt: skip
    except confinement.ConfinementUnavailable as error:
        raise ReaderStopped(f"its protection is not available: {error}") from None
    except OSError:
        raise ReaderStopped(_FAILED) from None
    with process, ThreadPoolExecutor(max_workers=2) as pool:
        try:
            return _receive(process, content, pool)
        finally:
            process.kill()  # also ends both pool tasks. Has no effect after a normal finish
