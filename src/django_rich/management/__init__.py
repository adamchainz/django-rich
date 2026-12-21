from __future__ import annotations

import sys
from functools import cached_property
from typing import Any, TextIO

from django.core.management import BaseCommand, CommandError
from rich.console import Console


class RichCommand(BaseCommand):
    def __init__(
        self,
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
        no_color: bool = False,
        force_color: bool = False,
    ):
        super().__init__(stdout, stderr, no_color, force_color)
        self._setup_consoles(stdout, stderr, no_color, force_color)

    def execute(self, *args: Any, **options: Any) -> str | None:
        force_color: bool = options["force_color"]
        no_color: bool = options["no_color"]
        stdout: TextIO | None = options.get("stdout")
        stderr: TextIO | None = options.get("stderr")

        # Duplicate check from Django, since we’re running first.
        if force_color and no_color:
            raise CommandError(
                "The --no-color and --force-color options can't be used together."
            )

        self._setup_consoles(stdout, stderr, no_color, force_color)

        return super().execute(*args, **options)

    def _setup_consoles(
        self,
        stdout: TextIO | None,
        stderr: TextIO | None,
        no_color: bool | None,
        force_color: bool | None,
    ) -> None:
        force_terminal: bool | None = None
        if no_color:
            force_terminal = False
        elif force_color:
            force_terminal = True

        self._console_stdout = stdout
        self._console_stderr = stderr
        self._console_force_terminal = force_terminal

        # Drop any cached consoles, so they are rebuilt with the new settings
        # on next access.
        self.__dict__.pop("console", None)
        self.__dict__.pop("err_console", None)

    @cached_property
    def console(self) -> Console:
        return self.make_rich_console(
            file=(self._console_stdout or sys.stdout),
            force_terminal=self._console_force_terminal,
        )

    @cached_property
    def err_console(self) -> Console:
        return self.make_rich_console(
            file=(self._console_stderr or sys.stderr),
            force_terminal=self._console_force_terminal,
            stderr=True,
        )

    def make_rich_console(self, **kwargs: Any) -> Console:
        return Console(**kwargs)
