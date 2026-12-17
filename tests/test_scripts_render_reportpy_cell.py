"""Issue #234: pin boundary behaviour of cell() in scripts/render_report.py.

cell() prepares untrusted chain-derived strings for Markdown table cells by
collapsing line breaks (with surrounding spaces/tabs) to a single space and
delegating markup escaping, bidi stripping, and mention neutralisation to
escape(). No production code is modified; escaping and the hidden state
comment remain unchanged.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_report  # noqa: E402


class TestRenderReportCellBoundary(unittest.TestCase):
    """Focused boundary and representative tests for render_report.cell()."""

    def test_representative_plain_text_unchanged(self) -> None:
        self.assertEqual(render_report.cell("komunitin.org"), "komunitin.org")
        self.assertEqual(render_report.cell("account-threshold-ok"), "account-threshold-ok")

    def test_representative_non_latin_text_preserved(self) -> None:
        self.assertEqual(render_report.cell("café"), "café")

    def test_boundary_empty_string(self) -> None:
        self.assertEqual(render_report.cell(""), "")

    def test_boundary_non_string_values_coerced(self) -> None:
        self.assertEqual(render_report.cell(None), "None")
        self.assertEqual(render_report.cell(0), "0")
        self.assertEqual(render_report.cell(42), "42")

    def test_boundary_line_breaks_and_surrounding_indent_collapsed(self) -> None:
        self.assertEqual(render_report.cell("first \n  second"), "first second")
        self.assertEqual(render_report.cell("first\r\n\tsecond"), "first second")
        self.assertEqual(render_report.cell("first\rsecond"), "first second")
        self.assertEqual(render_report.cell("line1\n\nline2"), "line1  line2")

    def test_boundary_markdown_specials_and_pipes_escaped(self) -> None:
        raw = r"a|b*c_d[e]<f>#g~h`i&j\k"
        result = render_report.cell(raw)
        self.assertEqual(result, r"a\|b\*c\_d\[e\]\<f\>\#g\~h\`i\&j\\k")

    def test_boundary_mentions_and_bidi_neutralised(self) -> None:
        result = render_report.cell("ping @all and \u202espoof\u200b")
        self.assertEqual(result, "ping @&#8203;all and spoof")
        self.assertNotIn("\u202e", result)
        self.assertNotIn("\u200b", result)

    def test_boundary_combined_hostile_multiline_cell(self) -> None:
        hostile = "ok\n  | injected | @team \u202e# heading"
        result = render_report.cell(hostile)
        self.assertNotIn("\n", result)
        self.assertNotIn("\r", result)
        self.assertEqual(result, r"ok \| injected \| @&#8203;team \# heading")


if __name__ == "__main__":
    unittest.main()
