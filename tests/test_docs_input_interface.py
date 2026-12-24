#!/usr/bin/env python3
"""Test that the site's input table and the README example agree with `action.yml`.

Per Issue #120. `action.yml` declares the inputs. Two other surfaces describe the same interface
and neither is derived from it, so a reader of the published page could not discover an input the
action accepts. Reads text, never a YAML parser, and reuses the extractor CI already trusts for
`action.yml` (`input_names` in `scripts/check_action.py`).

1. The rows of the spec table in `site/index.html` name exactly the declared inputs, in
   declaration order.
2. Every name in the README's `with:` example is declared, and the example is a subset: it is an
   example, not a second reference, so it is not required to list them all.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from check_action import input_names  # noqa: E402

SPEC_ROW = re.compile(r'<td class="spec-name"><code>([a-z0-9-]+)</code></td>')
USES = re.compile(r"^\s*-?\s*uses:\s*posture-sec/stellar-posture-watch@")
KEY = re.compile(r"^(\s+)([a-z0-9-]+):")


def declared() -> list[str]:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    return list(input_names(text.splitlines()))


def site_inputs(html: str) -> list[str]:
    """The input names in the spec table, in page order."""
    start = html.index('class="spec-table"')
    end = html.index("</table>", start)
    return SPEC_ROW.findall(html[start:end])


def readme_with_inputs(readme: str) -> list[str]:
    """The keys of the `with:` block that follows the action's `uses:` line in the README."""
    lines = readme.splitlines()
    for index, line in enumerate(lines):
        if not USES.match(line):
            continue
        names: list[str] = []
        in_with = False
        with_indent = 0
        for follow in lines[index + 1 :]:
            if not follow.strip():
                break
            key = KEY.match(follow)
            if key is None:
                break
            indent = len(key.group(1))
            if not in_with:
                if key.group(2) == "with":
                    in_with, with_indent = True, indent
                continue
            if indent <= with_indent:
                break
            names.append(key.group(2))
        if names:
            return names
    raise AssertionError("README.md has no `with:` block under the action's `uses:` line")


class TestDocsInputInterface(unittest.TestCase):
    def test_extractors_read_the_shapes_they_are_given(self) -> None:
        html = (
            '<table class="spec-table"><tbody>'
            '<tr><td class="spec-name"><code>a-b</code></td></tr>'
            '<tr><td class="spec-name"><code>c</code></td></tr>'
            "</tbody></table>"
            '<td class="spec-name"><code>outside</code></td>'
        )
        self.assertEqual(site_inputs(html), ["a-b", "c"])
        readme = (
            "```yaml\n"
            "    steps:\n"
            "      - uses: posture-sec/stellar-posture-watch@abc\n"
            "        with:\n"
            "          gauge-ref: x\n"
            "          fail-on: warn\n"
            "\n"
            "      - run: other\n"
            "```\n"
        )
        self.assertEqual(readme_with_inputs(readme), ["gauge-ref", "fail-on"])

    def test_site_table_lists_every_declared_input_in_declaration_order(self) -> None:
        names = declared()
        self.assertGreaterEqual(len(names), 10, f"too few inputs read from action.yml: {names}")
        rows = site_inputs((ROOT / "site" / "index.html").read_text(encoding="utf-8"))
        missing = [n for n in names if n not in rows]
        extra = [n for n in rows if n not in names]
        self.assertEqual(
            (missing, extra),
            ([], []),
            f"site/index.html spec table is missing {missing} and invents {extra} "
            f"against action.yml's {len(names)} inputs",
        )
        self.assertEqual(rows, names, "the site rows are not in action.yml's declaration order")

    def test_readme_example_is_a_subset_of_the_declared_inputs(self) -> None:
        names = set(declared())
        example = readme_with_inputs((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertTrue(example, "the README example passes no inputs")
        unknown = [n for n in example if n not in names]
        self.assertEqual(
            unknown, [], f"README.md passes inputs action.yml does not declare: {unknown}"
        )
        self.assertTrue(set(example) <= names)


if __name__ == "__main__":
    unittest.main()
