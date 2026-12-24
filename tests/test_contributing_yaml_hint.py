"""Documented Python snippets use the stdlib-only action checker (#130)."""

import ast
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ContributingHintTest(unittest.TestCase):
    def test_documented_inline_imports_are_standard_library(self) -> None:
        text = (ROOT / "CONTRIBUTING.md").read_text()
        for block in re.findall(r"```[^\n]*\n(.*?)```", text, re.S):
            for line in block.splitlines():
                args = shlex.split(line)
                if args[:2] != ["python3", "-c"]:
                    continue
                for node in ast.walk(ast.parse(args[2])):
                    names = []
                    if isinstance(node, ast.Import):
                        names = [alias.name for alias in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        names = [node.module]
                    for name in names:
                        self.assertIn(name.split(".")[0], sys.stdlib_module_names, name)
        self.assertIn("python3 scripts/check_action.py", text)

    def test_checker_runs_in_isolated_interpreter(self) -> None:
        result = subprocess.run(
            [sys.executable, "-I", "scripts/check_action.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (0, "check_action: action.yml holds its rules\n", ""),
        )
