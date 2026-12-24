#!/usr/bin/env python3
"""Hold the site's spec table and the example workflow to `action.yml` (issue #138).

`action.yml` declares the inputs, each with a required flag and, for optional inputs, a
default. The published Specs table in `site/index.html` describes the same interface, and
`example/workflow.yml` passes a subset of it under `with:`. Nothing compared the three
before this module:

1. Every declared input has one row in the Specs table, with no invented rows.
2. Each row's requirement badge and default cell agree with `action.yml`.
3. Every `with:` key in `example/workflow.yml` is documented in the table.

The files are read as text: no YAML parser and no HTML parser, only the standard library.
The extractor self-tests run against small strings so a broken parser cannot pass by
finding nothing.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / "action.yml"
SITE = ROOT / "site" / "index.html"
EXAMPLE = ROOT / "example" / "workflow.yml"

SPEC_ROW = re.compile(r"<tr>\s*(.*?)\s*</tr>", re.DOTALL)
NAME_CELL = re.compile(r'<td class="spec-name"><code>([a-z0-9-]+)</code></td>')
BADGE = re.compile(r'<span class="spec-badge (req|opt)">([^<]+)</span>')
DEFAULT_CELL = re.compile(r"<td><(?:em|code)>(.*?)</(?:em|code)></td>", re.DOTALL)
USES = re.compile(r"^\s*-?\s*uses:\s*posture-sec/stellar-posture-watch@")
KEY = re.compile(r"^(\s+)([a-z0-9-]+):(.*)$")
INPUT_HEADER = re.compile(r"^  ([a-z0-9-]+):\s*$")
PROPERTY = re.compile(r"^    ([a-z-]+):\s*(.+?)\s*$")


def normalise_default(value: str | None) -> str:
    """Strip YAML quoting and the table's markup so both sides compare as plain text."""
    if value is None:
        return "none"
    text = value.strip()
    if text.startswith('"') and text.endswith('"') and len(text) >= 2:
        text = text[1:-1]
    if text.lower() in {"", "none", "~", "null"}:
        return "none"
    return text


def parse_action_inputs(text: str) -> dict[str, dict[str, str]]:
    """The `inputs:` block read as indented text: name -> required and default."""
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.rstrip() == "inputs:")
    except StopIteration as exc:
        raise AssertionError("action.yml has no `inputs:` block") from exc
    inputs: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in lines[start + 1 :]:
        if line and not line.startswith(" "):
            break
        header = INPUT_HEADER.match(line)
        if header:
            current = header.group(1)
            inputs[current] = {"required": "false", "default": "none"}
            continue
        if current is None:
            continue
        prop = PROPERTY.match(line)
        if prop and prop.group(1) in {"required", "default"}:
            inputs[current][prop.group(1)] = normalise_default(prop.group(2))
    return inputs


def parse_spec_rows(html: str) -> list[tuple[str, str, str]]:
    """The Specs table rows as (name, requirement, default), in page order."""
    try:
        start = html.index('class="spec-table"')
        end = html.index("</table>", start)
    except ValueError as exc:
        raise AssertionError("site/index.html has no spec-table") from exc
    rows: list[tuple[str, str, str]] = []
    for row in SPEC_ROW.findall(html[start:end]):
        name = NAME_CELL.search(row)
        if name is None:
            continue
        badge = BADGE.search(row)
        default = DEFAULT_CELL.search(row)
        requirement = badge.group(2).strip() if badge else ""
        rows.append(
            (name.group(1), requirement, normalise_default(default.group(1) if default else ""))
        )
    return rows


def example_with_inputs(text: str) -> list[str]:
    """The keys of the `with:` block under the action's `uses:` line in the example."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not USES.match(line):
            continue
        names: list[str] = []
        with_indent: int | None = None
        for follow in lines[index + 1 :]:
            stripped = follow.strip()
            if not stripped or stripped.startswith("#"):
                continue
            key = KEY.match(follow)
            if key is None:
                break
            indent = len(key.group(1))
            if with_indent is None:
                if key.group(2) == "with":
                    with_indent = indent
                continue
            if indent <= with_indent:
                break
            names.append(key.group(2))
        if names:
            return names
    raise AssertionError(
        "example/workflow.yml has no `with:` block under the action's `uses:` line"
    )


class TestSiteSpecTable(unittest.TestCase):
    def setUp(self) -> None:
        self.action = parse_action_inputs(ACTION.read_text(encoding="utf-8"))
        self.rows = parse_spec_rows(SITE.read_text(encoding="utf-8"))
        self.by_name = {name: (requirement, default) for name, requirement, default in self.rows}

    def test_extractors_read_the_shapes_they_are_given(self) -> None:
        action = parse_action_inputs(
            "inputs:\n"
            "  first:\n"
            "    required: true\n"
            "  second:\n"
            "    required: false\n"
            '    default: "false"\n'
            "outputs:\n"
            "  ignored:\n"
        )
        self.assertEqual(
            action,
            {
                "first": {"required": "true", "default": "none"},
                "second": {"required": "false", "default": "false"},
            },
        )
        html = (
            '<table class="spec-table"><tbody>'
            '<tr><td class="spec-name"><code>first</code></td>'
            '<td><span class="spec-badge req">Required</span></td>'
            "<td><em>none</em></td></tr>"
            '<tr><td class="spec-name"><code>second</code></td>'
            '<td><span class="spec-badge opt">Optional</span></td>'
            "<td><code>false</code></td></tr>"
            "</tbody></table>"
        )
        self.assertEqual(
            parse_spec_rows(html), [("first", "Required", "none"), ("second", "Optional", "false")]
        )

    def test_spec_table_lists_every_declared_input_and_no_others(self) -> None:
        declared = set(self.action)
        documented = set(self.by_name)
        missing = sorted(declared - documented)
        extra = sorted(documented - declared)
        self.assertEqual(
            (missing, extra),
            ([], []),
            f"site/index.html spec table is missing {missing} and invents {extra} "
            f"against action.yml's inputs",
        )

    def test_each_row_reports_the_declared_requirement_and_default(self) -> None:
        mismatches: list[str] = []
        for name, spec in sorted(self.action.items()):
            requirement, default = self.by_name[name]
            expected_requirement = "Required" if spec["required"] == "true" else "Optional"
            if requirement != expected_requirement:
                mismatches.append(
                    f"{name}: table says {requirement!r}, action.yml says {expected_requirement!r}"
                )
            if default != spec["default"]:
                mismatches.append(
                    f"{name}: table default {default!r} != action.yml default {spec['default']!r}"
                )
        self.assertEqual(mismatches, [], "\n".join(mismatches))

    def test_every_example_with_key_is_documented(self) -> None:
        example = example_with_inputs(EXAMPLE.read_text(encoding="utf-8"))
        self.assertTrue(example, "example/workflow.yml passes no inputs")
        missing = [name for name in example if name not in self.by_name]
        self.assertEqual(
            missing,
            [],
            f"example/workflow.yml passes inputs the site spec table does not document: {missing}",
        )

    def test_example_extractor_reads_a_with_block(self) -> None:
        text = (
            "steps:\n"
            "  - uses: posture-sec/stellar-posture-watch@abc\n"
            "    with:\n"
            "      gauge-ref: x\n"
            "      fail-on: warn\n"
            "\n"
            "  - run: other\n"
        )
        self.assertEqual(example_with_inputs(text), ["gauge-ref", "fail-on"])


if __name__ == "__main__":
    unittest.main()
