"""Run a command only while the private data volume is not mounted.

The guard checks whether each location exists. It never opens or lists the data.
"""

import argparse
import glob
import os
import subprocess
import sys
from collections.abc import Sequence

REFUSED = 3
COMMAND_NOT_STARTED = 127


def location_exists(pattern: str) -> bool:
    return bool(glob.glob(os.path.expanduser(pattern)))  # noqa: PTH111, PTH207


def refusal_reason(locations: Sequence[str]) -> str | None:
    if not locations:
        return "No data location is configured, so the check cannot run."
    if any(location_exists(location) for location in locations):
        return "The private data volume or folder is present. Eject it, then try again."
    return None


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-location", action="append", default=[])
    parser.add_argument("command", nargs="+")
    options = parser.parse_args(arguments)

    reason = refusal_reason(options.data_location)
    if reason:
        print(f"Build refused. {reason}", file=sys.stderr)
        return REFUSED
    try:
        # The command comes from the person or script that started the guard.
        return subprocess.run(options.command, check=False).returncode  # noqa: S603
    except OSError as error:
        print(f"Could not start the command: {error}", file=sys.stderr)
        return COMMAND_NOT_STARTED


if __name__ == "__main__":
    sys.exit(main())
