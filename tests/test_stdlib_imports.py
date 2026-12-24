#!/usr/bin/env python3
"""Enforce the standard-library-only rule for `scripts/` (issue #135).

`requirements-dev.txt` and `CONTRIBUTING.md` D-02 state that the scripts in `scripts/`
import nothing outside the standard library, so a consumer installs nothing at all. This
module walks every script's AST, compares each imported root module with
`sys.stdlib_module_names`, and refuses relative imports and sibling-script imports. The
local-module allowlist is deliberately empty.

Nothing here touches the network: this module uses only the standard library.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import ast
import sys
import tempfile
import unittest
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
LOCAL_ALLOWLIST: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class ImportRecord:
    """One absolute or relative import statement from a script."""

    path: Path
    module: str
    line: int
    level: int = 0


def collect_imports(path: Path) -> list[ImportRecord]:
    """Parse one script and return every `Import` and `ImportFrom` it contains."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    records: list[ImportRecord] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                records.append(ImportRecord(path=path, module=root, line=node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                module = "." * node.level + (node.module or "")
                records.append(
                    ImportRecord(
                        path=path,
                        module=module,
                        line=node.lineno,
                        level=node.level,
                    )
                )
            else:
                root = (node.module or "").split(".")[0]
                records.append(ImportRecord(path=path, module=root, line=node.lineno))
    records.sort(key=lambda record: (record.path, record.line, record.module))
    return records


def import_problem(
    record: ImportRecord,
    *,
    sibling_names: frozenset[str] = frozenset(),
    allowlist: frozenset[str] = LOCAL_ALLOWLIST,
) -> str | None:
    """Return a readable refusal for one import, or None when it obeys the rule."""
    location = f"{record.path}:{record.line}"
    if record.level > 0:
        return f"{location}: relative import {record.module!r} is not allowed"
    module = record.module
    if module in allowlist:
        return None
    if module in sibling_names:
        return f"{location}: import {module!r} names a sibling script, not a stdlib module"
    if module not in sys.stdlib_module_names:
        return f"{location}: import {module!r} is not in sys.stdlib_module_names"
    return None


def check_scripts(
    scripts: Iterable[Path],
    *,
    allowlist: frozenset[str] = LOCAL_ALLOWLIST,
) -> list[str]:
    """Check every given script and return one problem line per forbidden import."""
    paths = sorted(scripts)
    sibling_names = frozenset(path.stem for path in paths)
    problems: list[str] = []
    for path in paths:
        for record in collect_imports(path):
            problem = import_problem(record, sibling_names=sibling_names, allowlist=allowlist)
            if problem is not None:
                problems.append(problem)
    return problems


class TestStdlibImports(unittest.TestCase):
    """The scripts depend on the standard library and nothing else."""

    def test_the_local_allowlist_is_empty(self) -> None:
        self.assertEqual(LOCAL_ALLOWLIST, frozenset())

    def test_every_shipped_script_imports_only_the_standard_library(self) -> None:
        scripts = sorted(SCRIPTS.glob("*.py"))
        self.assertGreaterEqual(len(scripts), 6)
        problems = check_scripts(scripts)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_a_temporary_third_party_import_names_file_module_and_line(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="stdlib-imports-")
        self.addCleanup(temporary.cleanup)
        hostile = Path(temporary.name) / "hostile.py"
        hostile.write_text(
            "import os\nimport requests\nfrom yaml import safe_load\n",
            encoding="utf-8",
        )
        problems = check_scripts([hostile])
        self.assertEqual(len(problems), 2, "\n".join(problems))
        self.assertIn(f"{hostile}:2", problems[0])
        self.assertIn("requests", problems[0])
        self.assertIn("stdlib", problems[0])
        self.assertIn(f"{hostile}:3", problems[1])
        self.assertIn("yaml", problems[1])

    def test_a_relative_import_is_refused(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="stdlib-relative-")
        self.addCleanup(temporary.cleanup)
        script = Path(temporary.name) / "relative.py"
        script.write_text("from . import helper\n", encoding="utf-8")
        problems = check_scripts([script])
        self.assertEqual(len(problems), 1, "\n".join(problems))
        self.assertIn(f"{script}:1", problems[0])
        self.assertIn("relative import", problems[0])

    def test_a_sibling_script_import_is_refused(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="stdlib-sibling-")
        self.addCleanup(temporary.cleanup)
        helper = Path(temporary.name) / "helper.py"
        caller = Path(temporary.name) / "caller.py"
        helper.write_text("VALUE = 1\n", encoding="utf-8")
        caller.write_text("import helper\n", encoding="utf-8")
        problems = check_scripts([helper, caller])
        self.assertEqual(len(problems), 1, "\n".join(problems))
        self.assertIn(f"{caller}:1", problems[0])
        self.assertIn("helper", problems[0])
        self.assertIn("sibling", problems[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
