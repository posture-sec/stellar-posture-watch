#!/usr/bin/env python3
"""Tests that the README Checks paragraph names the pinned dev tool versions."""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
REQUIREMENTS = REPO / "requirements-dev.txt"

PIN_RE = re.compile(r"^(ruff|mypy)==([^\s\\]+)", re.MULTILINE)
CLAIM_RE = {
    "ruff": re.compile(r"`ruff`\s+([0-9][0-9A-Za-z.+-]*)"),
    "mypy": re.compile(r"`mypy`\s+([0-9][0-9A-Za-z.+-]*)"),
}


def read_pins(requirements: Path) -> dict[str, str]:
    text = requirements.read_text(encoding="utf-8")
    return {name: version for name, version in PIN_RE.findall(text)}


def checks_paragraph(readme: Path) -> str:
    text = readme.read_text(encoding="utf-8")
    section = text.split("## Checks", 1)[1]
    section = section.split("\n## ", 1)[0]
    return section.split("\n\n", 1)[1]


def compare(readme: Path, requirements: Path) -> list[str]:
    pins = read_pins(requirements)
    paragraph = checks_paragraph(readme)
    errors: list[str] = []
    for tool in ("ruff", "mypy"):
        match = CLAIM_RE[tool].search(paragraph)
        claimed = match.group(1) if match else "missing"
        pinned = pins.get(tool, "missing")
        if claimed != pinned:
            errors.append(f"{tool}: README claims {claimed}, requirements-dev.txt pins {pinned}")
    return errors


class TestToolVersionClaims(unittest.TestCase):
    def test_readme_matches_pins(self) -> None:
        self.assertEqual(compare(README, REQUIREMENTS), [])

    def test_unrelated_versions_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            requirements = root / "requirements-dev.txt"
            shutil.copyfile(README, readme)
            shutil.copyfile(REQUIREMENTS, requirements)
            text = readme.read_text(encoding="utf-8")
            text = text.replace(
                "`ruff` 0.17.6 and `mypy` 2.4.0",
                "`ruff` 0.17.6 and `mypy` 2.4.0 on Python 9.9.9 with `other` 8.8.8",
                1,
            )
            readme.write_text(text, encoding="utf-8")
            self.assertEqual(compare(readme, requirements), [])

    def test_bumped_pin_fails_and_prints_both_versions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            requirements = root / "requirements-dev.txt"
            shutil.copyfile(README, readme)
            shutil.copyfile(REQUIREMENTS, requirements)
            pins = read_pins(requirements)
            bumped = "9.9.9"
            text = requirements.read_text(encoding="utf-8")
            requirements.write_text(
                text.replace(f"ruff=={pins['ruff']}", f"ruff=={bumped}", 1), encoding="utf-8"
            )
            errors = compare(readme, requirements)
            self.assertEqual(len(errors), 1)
            self.assertIn(bumped, errors[0])
            self.assertIn(pins["ruff"], errors[0])


if __name__ == "__main__":
    unittest.main()
