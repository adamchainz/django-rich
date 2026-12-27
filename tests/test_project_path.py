from __future__ import annotations

from pathlib import Path

from django.test import SimpleTestCase

from django_rich.test import is_project_path


class IsProjectPathTests(SimpleTestCase):
    def test_project_file(self):
        assert is_project_path(str(Path.cwd() / "example" / "tests.py"))

    def test_virtual_environment_in_project(self):
        path = Path.cwd() / ".venv" / "lib" / "python3" / "site-packages" / "example.py"
        assert not is_project_path(str(path))

    def test_sibling_directory(self):
        assert not is_project_path(f"{Path.cwd()}-other/tests.py")

    def test_not_a_file(self):
        assert not is_project_path("<string>")
