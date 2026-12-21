from __future__ import annotations

import os
from inspect import Parameter, Signature, signature
from io import StringIO
from typing import Any
from unittest import mock

import pytest
from django.core.management import BaseCommand, CommandError
from django.core.management import call_command as base_call_command
from django.test import SimpleTestCase
from rich.console import Console

from django_rich.management import RichCommand
from tests.testapp.management.commands.example import Command as ExampleCommand


def strip_annotations(original: Signature) -> Signature:
    return Signature(
        parameters=[
            param.replace(annotation=Parameter.empty)
            for param in original.parameters.values()
        ]
    )


class FakeTtyStringIO(StringIO):
    def isatty(self) -> bool:
        return True


def call_command(command: BaseCommand | str, *args: str, **kwargs: Any) -> None:
    # Ensure rich uses colouring and consistent width
    with mock.patch.dict(os.environ, TERM="", COLUMNS="80"):
        base_call_command(command, *args, **kwargs)


class RichCommandTests(SimpleTestCase):
    def test_init_signature(self):
        rc_signature = strip_annotations(signature(RichCommand.__init__))

        assert rc_signature == signature(BaseCommand.__init__)

    def test_execute_signature(self):
        rc_signature = strip_annotations(signature(RichCommand.execute))

        assert rc_signature == signature(BaseCommand.execute)

    def test_combined_color_flags_error(self):
        with pytest.raises(CommandError) as excinfo:
            call_command("example", "--no-color", "--force-color")

        assert (
            str(excinfo.value)
            == "The --no-color and --force-color options can't be used together."
        )

    def test_output_non_tty(self):
        stdout = StringIO()

        call_command("example", stdout=stdout)

        assert stdout.getvalue() == "Alert!\n"

    def test_output_tty(self):
        stdout = FakeTtyStringIO()

        call_command("example", stdout=stdout)

        assert stdout.getvalue() == "\x1b[1;31mAlert!\x1b[0m\n"

    def test_output_tty_no_color(self):
        stdout = FakeTtyStringIO()

        call_command("example", "--no-color", stdout=stdout)

        assert stdout.getvalue() == "Alert!\n"

    def test_output_force_color(self):
        stdout = StringIO()

        call_command("example", "--force-color", stdout=stdout)

        assert stdout.getvalue() == "\x1b[1;31mAlert!\x1b[0m\n"

    def test_output_make_rich_console(self):
        class TestCommand(ExampleCommand):
            def make_rich_console(self, **kwargs: Any) -> Console:
                return super().make_rich_console(
                    **kwargs, markup=False, highlight=False
                )

        stdout = FakeTtyStringIO()

        call_command(TestCommand(), stdout=stdout)

        assert stdout.getvalue() == "[bold red]Alert![/bold red]\n"

    def test_output_make_rich_console_err_console(self):
        class TestCommand(ExampleCommand):
            def make_rich_console(self, **kwargs: Any) -> Console:
                return super().make_rich_console(
                    **kwargs, markup=False, highlight=False
                )

            def handle(self, *args: Any, **options: Any) -> None:
                self.err_console.print("[bold red]Alert![/bold red]")

        stderr = FakeTtyStringIO()

        call_command(TestCommand(), stderr=stderr)

        assert stderr.getvalue() == "[bold red]Alert![/bold red]\n"

    def test_console_reset_on_execute(self):
        command = ExampleCommand()
        stdout1 = StringIO()
        stdout2 = StringIO()

        call_command(command, stdout=stdout1)
        call_command(command, stdout=stdout2)

        assert stdout1.getvalue() == "Alert!\n"
        assert stdout2.getvalue() == "Alert!\n"

    def test_console_default_file(self):
        command = ExampleCommand()

        with mock.patch("sys.stdout", new=StringIO()) as stdout:
            assert command.console.file is stdout

    def test_console_assignment(self):
        command = ExampleCommand()
        console = Console()

        command.console = console

        assert command.console is console


class ErrConsoleCommand(RichCommand):
    def handle(self, *args: Any, **options: Any) -> None:
        self.err_console.print("[bold red]Alert![/bold red]")


class RichCommandErrConsoleTests(SimpleTestCase):
    def test_output_non_tty(self):
        stdout = StringIO()
        stderr = StringIO()

        call_command(ErrConsoleCommand(), stdout=stdout, stderr=stderr)

        assert stdout.getvalue() == ""
        assert stderr.getvalue() == "Alert!\n"

    def test_output_tty(self):
        stderr = FakeTtyStringIO()

        call_command(ErrConsoleCommand(), stderr=stderr)

        assert stderr.getvalue() == "\x1b[1;31mAlert!\x1b[0m\n"

    def test_output_tty_no_color(self):
        stderr = FakeTtyStringIO()

        call_command(ErrConsoleCommand(), "--no-color", stderr=stderr)

        assert stderr.getvalue() == "Alert!\n"

    def test_output_force_color(self):
        stderr = StringIO()

        call_command(ErrConsoleCommand(), "--force-color", stderr=stderr)

        assert stderr.getvalue() == "\x1b[1;31mAlert!\x1b[0m\n"

    def test_output_init_stderr(self):
        stderr = FakeTtyStringIO()
        command = ErrConsoleCommand(stderr=stderr, no_color=True)

        command.handle()

        assert stderr.getvalue() == "Alert!\n"

    def test_default_file(self):
        command = ErrConsoleCommand()

        with mock.patch("sys.stderr", new=StringIO()) as stderr:
            assert command.err_console.file is stderr
            assert command.err_console.stderr is True

    def test_subclass_property(self):
        stderr = StringIO()
        console = Console(file=stderr)

        class TestCommand(ErrConsoleCommand):
            @property
            def err_console(self) -> Console:
                return console

        command = TestCommand()
        call_command(command)

        assert command.err_console is console
        assert stderr.getvalue() == "Alert!\n"


class RichCommandLazyTests(SimpleTestCase):
    def test_not_created_until_used(self):
        calls: list[dict[str, Any]] = []

        class TestCommand(ExampleCommand):
            def make_rich_console(self, **kwargs: Any) -> Console:
                calls.append(kwargs)
                return super().make_rich_console(**kwargs)

        command = TestCommand(stdout=StringIO())

        assert calls == []

        call_command(command, stdout=StringIO())

        # Only stdout console created, once.
        assert len(calls) == 1
        assert "stderr" not in calls[0]

    def test_cached(self):
        command = ExampleCommand()

        assert command.console is command.console
        assert command.err_console is command.err_console
        assert command.console is not command.err_console
