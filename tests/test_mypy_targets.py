#!/usr/bin/env python3
"""Tests that the mypy target list tracks the repository tree."""

from __future__ import annotations

import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PYPROJECT = REPO / "pyproject.toml"


def mypy_files(pyproject: Path) -> list[str]:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return list(data["tool"]["mypy"]["files"])


def missing_scripts(root: Path, targets: list[str]) -> list[str]:
    listed = set(targets)
    return sorted(
        str(path.relative_to(root))
        for path in (root / "scripts").glob("*.py")
        if str(path.relative_to(root)) not in listed
    )


def missing_listed(root: Path, targets: list[str]) -> list[str]:
    return sorted(target for target in targets if not (root / target).is_file())


class TestMypyTargets(unittest.TestCase):
    def test_every_script_is_a_target(self) -> None:
        targets = mypy_files(PYPROJECT)
        missing = missing_scripts(REPO, targets)
        self.assertEqual(missing, [], f"scripts missing from mypy files: {missing}")

    def test_every_listed_target_exists(self) -> None:
        targets = mypy_files(PYPROJECT)
        missing = missing_listed(REPO, targets)
        self.assertEqual(missing, [], f"mypy files missing on disk: {missing}")

    def test_new_script_fails_and_deleted_target_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "tests").mkdir()
            for path in REPO.joinpath("scripts").glob("*.py"):
                shutil.copyfile(path, root / "scripts" / path.name)
            for path in REPO.joinpath("tests").glob("test_*.py"):
                shutil.copyfile(path, root / "tests" / path.name)
            pyproject = root / "pyproject.toml"
            shutil.copyfile(PYPROJECT, pyproject)
            targets = mypy_files(pyproject)

            (root / "scripts" / "new_tool.py").write_text("", encoding="utf-8")
            self.assertEqual(missing_scripts(root, targets), ["scripts/new_tool.py"])

            (root / targets[0]).unlink()
            self.assertIn(targets[0], missing_listed(root, targets))


if __name__ == "__main__":
    unittest.main()
