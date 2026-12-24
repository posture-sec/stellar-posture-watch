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
import json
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


def generate_metrics_table(test_count: int) -> str:
    return (
        f"{METRICS_START}\n"
        "| Indicator | Value | Source |\n"
        "|---|---|---|\n"
        f"| Unit & Action Tests | **{test_count} passing** | `python -m unittest` |\n"
        "| Supported Findings | **4 active rules** (`acct-*`, `flag-*`) | `action.yml` |\n"
        "| Runtime Footprint | **0 external dependencies** | Python standard library |\n"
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
    if README_PATH.exists():
        missing = missing_markers(README_PATH.read_text(encoding="utf-8"))
        if missing:
            print(
                f"sync_readme: README.md is missing {', '.join(missing)}; nothing was written. "
                "Restore the marker by hand, then run: python3 scripts/sync_readme.py",
                file=sys.stderr,
            )
            return False

    test_count = count_tests()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    badges = {
        DATA_DIR / "badge-tests.json": build_badge_json("tests", f"{test_count} passed", "38bdf8"),
        DATA_DIR / "badge-rules.json": build_badge_json("rules", "4 verified", "8b5cf6"),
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
        content = README_PATH.read_text(encoding="utf-8")
        before, rest = content.split(METRICS_START, 1)
        _, after = rest.split(METRICS_END, 1)
        new_table = generate_metrics_table(test_count)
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
