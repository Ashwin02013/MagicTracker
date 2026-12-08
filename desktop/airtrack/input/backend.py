"""Input backend abstraction: Windows SendInput, macOS Quartz, Linux uinput, or a recorder for tests."""
from __future__ import annotations

import sys
from typing import List, Protocol, Tuple


class InputBackend(Protocol):
    def move_relative(self, dx: int, dy: int) -> None: ...
    def mouse_button(self, button: str, down: bool) -> None: ...  # button: l|r|m
    def wheel(self, vertical: int, horizontal: int) -> None: ...
    def key(self, vk: int, down: bool) -> None: ...
    def unicode_unit(self, code_unit: int, down: bool) -> None: ...


class RecordingInput:
    """Records every call; used by tests and by non-Windows dry runs."""

    def __init__(self, echo: bool = False):
        self.events: List[Tuple] = []
        self.echo = echo

    def _rec(self, *ev):
        self.events.append(ev)
        if self.echo:
            print("[dry-run input]", *ev)

    def move_relative(self, dx, dy):
        self._rec("move", dx, dy)

    def mouse_button(self, button, down):
        self._rec("button", button, down)

    def wheel(self, vertical, horizontal):
        self._rec("wheel", vertical, horizontal)

    def key(self, vk, down):
        self._rec("key", vk, down)

    def unicode_unit(self, code_unit, down):
        self._rec("uni", code_unit, down)


def get_backend(dry_run_echo: bool = False) -> InputBackend:
    """Real input injection for this OS. Set AIRTRACK_DRY_RUN=1 to only print events."""
    import os

    if os.environ.get("AIRTRACK_DRY_RUN"):
        return RecordingInput(echo=True)
    if sys.platform == "win32":
        from .winapi import WindowsInput

        return WindowsInput()
    if sys.platform == "darwin":
        from .macos import MacInput

        return MacInput()
    if sys.platform.startswith("linux"):
        from .linuxuinput import LinuxInput

        return LinuxInput()
    return RecordingInput(echo=dry_run_echo)
