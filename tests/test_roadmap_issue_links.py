#!/usr/bin/env python3
"""Hold every Phase 9 roadmap row to one unique `**Issue:**` reference (issue #136).

The Phase 9 rows in `ROADMAP.md` are the source of truth each backlog issue quotes. A row
that loses its marker, cites the same issue as its neighbour, or points at a number outside
the expected set turns the roadmap into a stale task description. This module parses the
Phase 9 block as rows with continuation lines, checks the marker count, uniqueness and
expected set, and proves the checker fails on mutated temporary copies.

Nothing here touches the network: the expected set is data in this file.

Run: python3 -m unittest discover -s tests -t tests
"""

from __future__ import annotations

import re
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROADMAP = ROOT / "ROADMAP.md"
PHASE_NINE_PREFIX = "### Phase 9:"
TASK_RE = re.compile(r"^- \[([ x~])\] \*\*(\d+\.\d+)\*\*")
ISSUE_RE = re.compile(r"\*\*Issue:\*\*\s*#(\d+)")

#: Issue numbers currently cited by Phase 9 rows, plus the four rows added for #134 to #137.
EXPECTED_ISSUES: frozenset[int] = frozenset(
    {
        20,
        21,
        22,
        23,
        24,
        25,
        35,
        36,
        37,
        38,
        39,
        41,
        42,
        43,
        44,
        45,
        46,
        47,
        48,
        49,
        50,
        51,
        52,
        53,
        54,
        55,
        56,
        57,
        58,
        59,
        60,
        61,
        62,
        63,
        64,
        65,
        66,
        67,
        68,
        69,
        70,
        71,
        72,
        73,
        74,
        75,
        76,
        77,
        78,
        79,
        80,
        81,
        82,
        83,
        84,
        85,
        86,
        87,
        89,
        90,
        91,
        92,
        93,
        94,
        96,
        98,
        100,
        102,
        104,
        106,
        108,
        110,
        120,
        122,
        124,
        126,
        128,
        130,
        132,
        133,
        134,
        135,
        136,
        137,
        138,
        139,
        140,
        141,
        142,
        143,
        144,
        145,
        146,
        147,
        148,
        149,
        150,
        151,
        152,
        153,
        186,
        187,
        188,
        189,
        190,
        191,
        192,
        193,
        194,
        195,
        196,
        197,
        198,
        199,
        200,
        201,
        202,
        203,
        204,
        205,
        206,
        207,
        208,
        209,
        210,
        211,
        212,
        213,
        214,
        215,
        216,
        217,
        218,
        219,
        220,
        221,
        222,
        223,
        224,
        225,
        226,
        227,
        228,
        229,
        230,
        231,
        232,
        233,
        234,
        235,
        236,
        237,
        238,
        239,
        240,
        241,
        242,
        243,
        244,
        245,
        246,
        247,
        248,
        249,
        250,
        251,
        252,
        253,
        254,
        255,
        112,
        114,
        116,
        118,
    }
)


@dataclass(frozen=True, slots=True)
class TaskRow:
    """One Phase 9 task row and the issue numbers found in its continuation lines."""

    task_id: str
    line: int
    issues: tuple[int, ...]


def parse_phase_nine_rows(text: str) -> list[TaskRow]:
    """Parse the Phase 9 block into task rows, joining multi-line row bodies."""
    rows: list[TaskRow] = []
    in_phase = False
    current_id: str | None = None
    current_line = 0
    chunks: list[str] = []
    collecting = False

    def flush() -> None:
        nonlocal current_id, current_line, chunks, collecting
        if current_id is None:
            return
        body = " ".join(" ".join(chunks).split())
        issues = tuple(int(number) for number in ISSUE_RE.findall(body))
        rows.append(TaskRow(task_id=current_id, line=current_line, issues=issues))
        current_id = None
        current_line = 0
        chunks = []
        collecting = False

    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith(PHASE_NINE_PREFIX):
            in_phase = True
            continue
        if in_phase and line.startswith("## "):
            flush()
            break
        if not in_phase:
            continue
        match = TASK_RE.match(line)
        if match:
            flush()
            current_id = match.group(2)
            current_line = number
            chunks = [line]
            collecting = True
        elif current_id is not None and collecting:
            if line[:1] in {" ", "\t"}:
                chunks.append(line)
            elif line.strip():
                collecting = False
    else:
        flush()
    return rows


def find_issue_link_problems(
    roadmap_text: str,
    expected: frozenset[int] = EXPECTED_ISSUES,
) -> list[str]:
    """Return one readable problem per missing, duplicated, unexpected or shared link."""
    rows = parse_phase_nine_rows(roadmap_text)
    problems: list[str] = []
    owners: dict[int, list[TaskRow]] = {}
    for row in rows:
        if not row.issues:
            problems.append(
                f"ROADMAP.md:{row.line}: task {row.task_id}: missing **Issue:** reference"
            )
        elif len(row.issues) > 1:
            listed = ", ".join(f"#{issue}" for issue in row.issues)
            problems.append(
                f"ROADMAP.md:{row.line}: task {row.task_id}: duplicated **Issue:** "
                f"references ({listed})"
            )
        for issue in row.issues:
            if issue not in expected:
                problems.append(
                    f"ROADMAP.md:{row.line}: task {row.task_id}: unexpected issue link #{issue}"
                )
            owners.setdefault(issue, []).append(row)
    for issue, rows_with_issue in sorted(owners.items()):
        first = rows_with_issue[0]
        for duplicate in rows_with_issue[1:]:
            problems.append(
                f"ROADMAP.md:{duplicate.line}: task {duplicate.task_id}: duplicated issue link "
                f"#{issue} already used by task {first.task_id} at line {first.line}"
            )
    return problems


class TestRoadmapIssueLinks(unittest.TestCase):
    """Phase 9 rows carry exactly one unique, expected issue marker each."""

    def setUp(self) -> None:
        self.text = ROADMAP.read_text(encoding="utf-8")

    def test_the_committed_phase_nine_rows_are_clean(self) -> None:
        problems = find_issue_link_problems(self.text)
        self.assertEqual(problems, [], "\n".join(problems))
        self.assertGreaterEqual(len(parse_phase_nine_rows(self.text)), 122)

    def test_deleting_a_marker_from_a_temporary_copy_is_reported(self) -> None:
        mutated = self.text.replace(
            "closed locally 2026-11-21. **Issue:** #20.",
            "closed locally 2026-11-21.",
            1,
        )
        self.assertNotEqual(mutated, self.text)
        temporary = tempfile.TemporaryDirectory(prefix="roadmap-issue-links-")
        self.addCleanup(temporary.cleanup)
        copy = Path(temporary.name) / "ROADMAP.md"
        copy.write_text(mutated, encoding="utf-8")
        problems = find_issue_link_problems(copy.read_text(encoding="utf-8"))
        self.assertTrue(
            any("task 9.1" in problem and "missing" in problem for problem in problems),
            "\n".join(problems),
        )

    def test_two_markers_in_one_row_are_reported_as_duplicated(self) -> None:
        mutated = self.text.replace(
            "closed locally 2026-11-21. **Issue:** #20.",
            "closed locally 2026-11-21. **Issue:** #20. **Issue:** #20.",
            1,
        )
        problems = find_issue_link_problems(mutated)
        self.assertTrue(
            any("task 9.1" in problem and "duplicated" in problem for problem in problems),
            "\n".join(problems),
        )

    def test_an_unexpected_issue_number_is_reported(self) -> None:
        mutated = self.text.replace(
            "closed locally 2026-11-21. **Issue:** #20.",
            "closed locally 2026-11-21. **Issue:** #999.",
            1,
        )
        problems = find_issue_link_problems(mutated)
        self.assertTrue(
            any(
                "task 9.1" in problem and "unexpected" in problem and "#999" in problem
                for problem in problems
            ),
            "\n".join(problems),
        )

    def test_the_same_issue_on_two_rows_is_reported_as_duplicated(self) -> None:
        mutated = self.text.replace(
            "covers mode validation; closed locally 2026-11-21. **Issue:** #21.",
            "covers mode validation; closed locally 2026-11-21. **Issue:** #20.",
            1,
        )
        self.assertNotEqual(mutated, self.text)
        problems = find_issue_link_problems(mutated)
        self.assertTrue(
            any(
                "task 9.2" in problem and "duplicated issue link #20" in problem
                for problem in problems
            ),
            "\n".join(problems),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
