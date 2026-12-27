"""Start the interview. The owner runs this in Terminal, outside Claude."""

import argparse
import os
import readline  # noqa: F401  (lets the owner edit an answer with the arrow keys)
import sqlite3
import sys
from collections.abc import Sequence

from career_agent.db.agents import Database
from career_agent.interview.session import run_check_in, run_interview
from career_agent.paths import UnsafeDataLocation, VolumeNotMounted, data_dir, private_database_path

# Set by Claude Code and by automated jobs, which record what is typed and shown.
RECORDED_ENVIRONMENTS = ("CLAUDECODE", "CI")


def _in_owner_terminal() -> bool:
    recorded = any(os.environ.get(name) for name in RECORDED_ENVIRONMENTS)
    return sys.stdin.isatty() and sys.stdout.isatty() and not recorded


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--practice", action="store_true", help="try it out; nothing is saved")
    parser.add_argument("--check-in", action="store_true", help="run the monthly check-in")
    options = parser.parse_args(arguments)

    if not options.practice and not _in_owner_terminal():
        print("Run the real interview yourself in the Terminal app.", file=sys.stderr)
        return 1
    try:
        path = ":memory:" if options.practice else private_database_path(data_dir())
        database = Database(path)
    except (UnsafeDataLocation, VolumeNotMounted, OSError, sqlite3.Error) as error:
        print(f"Could not open the private database. {error}", file=sys.stderr)
        return 1
    if options.practice:
        print("PRACTICE MODE: use made-up answers. Everything is discarded when you finish.")
    try:
        (run_check_in if options.check_in else run_interview)(database, input, print)
    except KeyboardInterrupt:
        print("\nStopped.")
    except sqlite3.Error as error:
        print(f"Could not save the last answer. {error}", file=sys.stderr)
        return 1
    finally:
        database.close()
    print("Practice answers discarded." if options.practice else f"Answers saved to {path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
