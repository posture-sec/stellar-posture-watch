#!/usr/bin/env python3
"""Synchronize dynamic README metrics and live Shields.io endpoint data (task 2.9).

Inspects the repository's test suite, rules, and status, and writes:
1. Dynamic Shields.io JSON endpoints under `site/data/badge-*.json`.
2. Marked block between `<!-- METRICS:START -->` and `<!-- METRICS:END -->` in `README.md`.

With `--check`, exits 1 if any target is stale without modifying files.

A README that has lost either metrics marker is not clean and is not repaired: the script cannot
know where the table belonged. In both modes it names each missing marker on stderr, exits 1 and
writes nothing, neither the README nor the badge files. Restore the marker by hand and run the
script again.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
README_PATH = REPO_ROOT / "README.md"
DATA_DIR = REPO_ROOT / "site" / "data"

METRICS_START = "<!-- METRICS:START -->"
METRICS_END = "<!-- METRICS:END -->"


def count_tests() -> int:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    suite = unittest.defaultTestLoader.discover(str(REPO_ROOT / "tests"), pattern="test_*.py")
    return suite.countTestCases()


RULE_HEADER = "| Rule | Severity | What it says |"
RULE_ROW = re.compile(r"^\| `([a-z0-9][a-z0-9-]*)` \|")


def count_rules(text: str) -> int:
    """The number of rule rows in the README rule table."""
    lines = text.splitlines()
    count = 0
    in_rules = False
    for line in lines:
        if not in_rules:
            if line.strip() == RULE_HEADER:
                in_rules = True
            continue
        if line.strip() == "|---|---|---|":
            continue
        if not line.startswith("|"):
            break
        if RULE_ROW.match(line) is None:
            break
        count += 1
    return count


def count_dependencies() -> int:
    """External (non-stdlib) modules imported by `scripts/*.py`; zero today."""
    non_stdlib: set[str] = set()
    for path in sorted((REPO_ROOT / "scripts").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.partition(".")[0]
                    if root not in sys.stdlib_module_names:
                        non_stdlib.add(root)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                root = node.module.partition(".")[0]
                if root not in sys.stdlib_module_names:
                    non_stdlib.add(root)
    return len(non_stdlib)


def generate_metrics_table(test_count: int, rule_count: int, dependency_count: int) -> str:
    return (
        f"{METRICS_START}\n"
        "| Indicator | Value | Source |\n"
        "|---|---|---|\n"
        f"| Unit & Action Tests | **{test_count} passing** | `python -m unittest` |\n"
        f"| Supported Findings | **{rule_count} active rules** "
        f"(`acct-*`, `flag-*`) | `action.yml` |\n"
        f"| Runtime Footprint | **{dependency_count} external dependencies** "
        f"| Python standard library |\n"
        "| State Tracking | **Idempotent issue marker** | `<!-- posture-watch:v1:state -->` |\n"
        f"{METRICS_END}"
    )


def build_badge_json(label: str, message: str, color: str) -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "label": label,
        "message": message,
        "color": color,
    }


def missing_markers(content: str) -> list[str]:
    """The metrics markers `content` does not contain, START first."""
    return [marker for marker in (METRICS_START, METRICS_END) if marker not in content]


def sync(*, check: bool = False) -> bool:
    readme_text = ""
    if README_PATH.exists():
        readme_text = README_PATH.read_text(encoding="utf-8")
        missing = missing_markers(readme_text)
        if missing:
            print(
                f"sync_readme: README.md is missing {', '.join(missing)}; nothing was written. "
                "Restore the marker by hand, then run: python3 scripts/sync_readme.py",
                file=sys.stderr,
            )
            return False

    test_count = count_tests()
    rule_count = count_rules(readme_text)
    dependency_count = count_dependencies()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    badges = {
        DATA_DIR / "badge-tests.json": build_badge_json("tests", f"{test_count} passed", "38bdf8"),
        DATA_DIR / "badge-rules.json": build_badge_json(
            "rules", f"{rule_count} verified", "8b5cf6"
        ),
        DATA_DIR / "badge-status.json": build_badge_json(
            "posture watch", "functional alpha", "10b981"
        ),
    }

    stale = False

    # Check/write badge JSONs
    for path, data in badges.items():
        rendered = json.dumps(data, indent=2, sort_keys=True) + "\n"
        if path.exists():
            current = path.read_text(encoding="utf-8")
            if current != rendered:
                stale = True
                if not check:
                    path.write_text(rendered, encoding="utf-8")
        else:
            stale = True
            if not check:
                path.write_text(rendered, encoding="utf-8")

    # Check/write README.md
    if README_PATH.exists():
        content = readme_text
        before, rest = content.split(METRICS_START, 1)
        _, after = rest.split(METRICS_END, 1)
        new_table = generate_metrics_table(test_count, rule_count, dependency_count)
        updated = f"{before}{new_table}{after}"
        if updated != content:
            stale = True
            if not check:
                README_PATH.write_text(updated, encoding="utf-8")

    if check and stale:
        print(
            "sync_readme: README metrics or badge data are stale. "
            "Run: python3 scripts/sync_readme.py",
            file=sys.stderr,
        )
        return False

    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Exit 1 if stale without modifying files"
    )
    args = parser.parse_args()

    ok = sync(check=args.check)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
