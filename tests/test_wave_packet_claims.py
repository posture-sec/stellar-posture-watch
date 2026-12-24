#!/usr/bin/env python3
"""Every number and runner the Wave packet states is traceable to this repository (issue #150).

`docs/WAVE_SUBMISSION.md` is what a program reviewer reads instead of the code. It once named a
test runner that is not installed, a test count that no job produced, and a Scorecard result with
no run behind it. This module reads the packet as text, with the standard library only, and holds
it to four rules:

1. It names the real runner, `python3 -m unittest discover -s tests -t tests`, and not `pytest`.
2. A headline test count equals the number in `site/data/badge-tests.json`, which
   `scripts/sync_readme.py` derives from the suite. A count kept as history stays inside a bullet
   that names the job id it came from.
3. Every Scorecard result is followed by the job, the commit or the date it came from.
4. Every Scorecard result also appears in `README.md` or `ROADMAP.md`, so a reviewer can find it
   somewhere that is not the packet.

The extractors are exercised on their own strings first so that a pass on the real file means
something. Nothing here reads the network.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKET = ROOT / "docs" / "WAVE_SUBMISSION.md"
README = ROOT / "README.md"
ROADMAP = ROOT / "ROADMAP.md"
BADGE = ROOT / "site" / "data" / "badge-tests.json"

RUNNER = "python3 -m unittest discover -s tests -t tests"
COUNT = re.compile(r"\b(\d[\d,]*)\s+(?:unit and integration\s+)?(?:test cases|tests|cases)\b")
SCORE = re.compile(
    r"(?:aggregate\s+\*{0,2}|\bScorecard[^\n.]*?\*\*)(\d{1,2}\.\d)\b"
    r"|\b(\d{1,2}\.\d)\*{0,2}\s+over\s+\d+\s+checks"
)
JOB = re.compile(r"\bjob\s+\d{6,}\b")
ATTRIBUTION = re.compile(
    r"\bjob\s+\d{6,}\b"
    r"|`[0-9a-f]{7,40}`"
    r"|\b20\d\d-\d\d-\d\d(?!\d)"
)
ITEM_BREAK = re.compile(r"\n\s*\n|\n(?=- |\||#)")


def items(text: str) -> list[str]:
    """The packet split into list items, table rows and paragraphs."""
    return [item for item in ITEM_BREAK.split(text) if item.strip()]


def headline_counts(text: str) -> list[int]:
    """Test counts that are not history: those in an item that names no job id."""
    found = []
    for item in items(text):
        if JOB.search(item):
            continue
        found.extend(int(m.group(1).replace(",", "")) for m in COUNT.finditer(item))
    return found


def scores(text: str) -> list[tuple[str, str]]:
    """Each Scorecard result with the text that follows it up to the next result."""
    found = []
    for item in items(text):
        matches = list(SCORE.finditer(item))
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(item)
            found.append((match.group(1) or match.group(2), item[match.end() : end]))
    return found


def stated_beside_scorecard(score: str, text: str) -> bool:
    """True when `score` stands as its own number within 300 characters of the word Scorecard.

    A bare substring test would accept 6.8 because 6.8 is somewhere inside a roadmap id or a
    version, so the number has to sit in a sentence about Scorecard.
    """
    flat = re.sub(r"\s+", " ", text)
    number = r"(?<![\d.])" + re.escape(score) + r"(?!\d)"
    return bool(
        re.search(rf"Scorecard.{{0,300}}?{number}", flat)
        or re.search(rf"{number}.{{0,300}}?Scorecard", flat)
    )


def badge_count() -> int:
    message = json.loads(BADGE.read_text(encoding="utf-8"))["message"]
    return int(message.split()[0])


class ExtractorTest(unittest.TestCase):
    def test_a_count_in_a_bullet_that_names_a_job_is_history(self) -> None:
        text = "- G1: job 126445751941 ran all 167 cases.\n- 185 unit and integration tests.\n"
        self.assertEqual(headline_counts(text), [185])

    def test_a_count_is_read_with_each_phrasing_the_packet_uses(self) -> None:
        for sentence, expected in (
            ("1015 tests", 1015),
            ("185 unit and integration tests", 185),
            ("all 167 cases", 167),
            ("1,015 test cases", 1015),
        ):
            with self.subTest(sentence):
                self.assertEqual(headline_counts(f"- {sentence}\n"), [expected])

    def test_a_roadmap_id_or_issue_number_is_not_a_count_or_a_score(self) -> None:
        text = "| Medium | A site | #15, roadmap 9.6 | the tests are the hard part |\n"
        self.assertEqual(headline_counts(text), [])
        self.assertEqual(scores(text), [])

    def test_scores_are_read_in_each_phrasing_the_packet_uses(self) -> None:
        for sentence, expected in (
            ("OpenSSF Scorecard aggregate 7.4 live", "7.4"),
            ("Scorecard run on `main` reads **7.4** over 18 checks", "7.4"),
            ("the result is **5.2** over 18 checks", "5.2"),
            ("a run reading 6.9 over 18 checks", "6.9"),
        ):
            with self.subTest(sentence):
                self.assertEqual([score for score, _ in scores(f"- {sentence}\n")], [expected])

    def test_each_score_keeps_only_the_text_up_to_the_next_score(self) -> None:
        text = (
            "- Scorecard: **5.2** over 18 checks (job 126460914087), "
            "7.4 over 18 checks (2026-11-09)\n"
        )
        (first, after_first), (second, after_second) = scores(text)
        self.assertEqual((first, second), ("5.2", "7.4"))
        self.assertTrue(JOB.search(after_first))
        self.assertIsNone(ATTRIBUTION.search(after_first.replace("job 126460914087", "")))
        self.assertIn("2026-11-09", after_second)

    def test_a_score_must_stand_as_its_own_number_beside_the_word_scorecard(self) -> None:
        text = (
            "The OpenSSF Scorecard result was **6.9** over 18 checks.\nSee roadmap 9.6.8 and v16.8."
        )
        self.assertTrue(stated_beside_scorecard("6.9", text))
        self.assertFalse(stated_beside_scorecard("6.8", text))
        self.assertFalse(stated_beside_scorecard("6.9", "6.9 appears here with no mention of it"))
        self.assertTrue(stated_beside_scorecard("5.2", "5.2 over 18 checks, the first Scorecard"))
        self.assertFalse(stated_beside_scorecard("5.2", "Scorecard " + "x" * 400 + " 5.2"))

    def test_attribution_accepts_a_job_a_backticked_commit_or_a_date(self) -> None:
        for text in ("job 126460914087", "at `8a308ac`", "as of 2026-11-09", "2026-11-04T08:00Z"):
            with self.subTest(text):
                self.assertIsNotNone(ATTRIBUTION.search(text))
        for text in ("live on main", "as of last week", "7.4 over 18 checks", "at 8a308ac"):
            with self.subTest(text):
                self.assertIsNone(ATTRIBUTION.search(text))


class WavePacketClaims(unittest.TestCase):
    def setUp(self) -> None:
        self.packet = PACKET.read_text(encoding="utf-8")

    def test_the_packet_names_the_real_runner(self) -> None:
        self.assertTrue(RUNNER in self.packet, f"{PACKET.name} does not name `{RUNNER}`")

    def test_the_packet_does_not_name_pytest(self) -> None:
        lines = [
            n for n, line in enumerate(self.packet.splitlines(), 1) if "pytest" in line.lower()
        ]
        self.assertEqual(lines, [], f"{PACKET.name} names pytest on line(s) {lines}; there is none")

    def test_the_runner_the_packet_names_is_the_one_the_readme_shows(self) -> None:
        self.assertTrue(RUNNER in README.read_text(encoding="utf-8"), f"{README.name} lacks it")

    def test_the_headline_count_equals_the_number_in_the_tests_badge(self) -> None:
        counts = headline_counts(self.packet)
        self.assertTrue(counts, "the packet states no headline test count to check")
        for count in counts:
            with self.subTest(count=count):
                self.assertEqual(count, badge_count(), f"{PACKET.name} says {count}")

    def test_a_count_kept_as_history_sits_beside_the_job_that_produced_it(self) -> None:
        for item in items(self.packet):
            for match in COUNT.finditer(item):
                if int(match.group(1).replace(",", "")) != badge_count():
                    with self.subTest(match.group(0)):
                        self.assertTrue(
                            JOB.search(item),
                            f"{match.group(0)!r} is a count with no job id beside it",
                        )

    def test_every_score_names_the_job_commit_or_date_it_came_from(self) -> None:
        found = scores(self.packet)
        self.assertGreaterEqual(len(found), 2, "expected at least two Scorecard results")
        for score, after in found:
            with self.subTest(score=score):
                self.assertTrue(
                    ATTRIBUTION.search(after),
                    f"Scorecard {score} has no job, commit or date after it",
                )

    def test_every_score_also_appears_in_the_readme_or_the_roadmap(self) -> None:
        elsewhere = README.read_text(encoding="utf-8") + ROADMAP.read_text(encoding="utf-8")
        for score, _ in scores(self.packet):
            with self.subTest(score=score):
                self.assertTrue(
                    stated_beside_scorecard(score, elsewhere),
                    f"{score} is not stated beside Scorecard in README.md or ROADMAP.md",
                )

    def test_the_packet_has_no_em_dash(self) -> None:
        self.assertFalse("\u2014" in self.packet, f"{PACKET.name} has an em dash")
        self.assertFalse(
            "\u2014" in Path(__file__).read_text(encoding="utf-8"), "this file has one"
        )


if __name__ == "__main__":
    unittest.main()
