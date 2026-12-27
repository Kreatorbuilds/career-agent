"""One switch that stops every external action. Anything unclear counts as on."""

from dataclasses import dataclass
from pathlib import Path


class KillSwitchOn(Exception):
    """External actions are stopped."""


@dataclass(frozen=True)
class KillSwitch:
    path: Path

    def is_on(self) -> bool:
        try:
            return self.path.read_bytes().strip() != b"off"
        except OSError:
            return True

    def require_off(self) -> None:
        if self.is_on():
            raise KillSwitchOn("The kill switch is on. No external action was taken.")

    def turn_on(self) -> None:
        self._write("on")

    def turn_off(self) -> None:
        self._write("off")

    def _write(self, state: str) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(f"{state}\n", encoding="utf-8")
        temporary.replace(self.path)
