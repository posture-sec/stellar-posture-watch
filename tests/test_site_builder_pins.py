#!/usr/bin/env python3
"""The workflow the site builder emits pins every `uses:` line (issue #152).

`site/assets/site.js` builds the YAML a visitor copies into their repository. The YAML is a
JavaScript template literal, so it is outside `ruff`, `mypy` and the other workflow pin test, which
reads `.github/workflows/`. This module reads the template as text, with the standard library
only and no Node, lists its `uses:` lines and refuses any that is not an immutable reference: a
full 40 character lowercase hex commit sha, or a local `./` path.

The checker is tested on its own strings first, so a pass on the real template means something.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_JS = ROOT / "site" / "assets" / "site.js"
EXAMPLE = ROOT / "example" / "workflow.yml"

USES = re.compile(r"^(?P<indent>\s*)(?:-\s+)?uses:\s*(?P<value>.*?)\s*$")
FULL_SHA = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
TEMPLATE_START = "const yaml = `"
TEMPLATE_END = "`;"


def uses_refs(text: str) -> list[tuple[int, str, str]]:
    """Each `uses:` line as (line number, reference, trailing comment)."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        match = USES.match(line)
        if match:
            reference, _, comment = match.group("value").partition(" #")
            found.append((number, reference.strip(), comment.strip()))
    return found


def ref_problems(text: str, first_line: int = 1, where: str = "line ") -> list[str]:
    """One message per `uses:` line that is neither a local path nor a full 40 hex sha.

    `first_line` is the file line that `text` starts on, so a message names the line a reader
    will find in the file and not the line inside an extracted template.
    """
    problems = []
    for template_line, reference, _ in uses_refs(text):
        number = template_line + first_line - 1
        if reference.startswith("./") and not any(char.isspace() for char in reference):
            continue
        if not FULL_SHA.fullmatch(reference):
            problems.append(f"{where}{number}: `uses: {reference}` is not a 40 hex sha or ./ path")
    return problems


def builder_yaml() -> tuple[str, int]:
    """The template literal in site.js, and the file line its first line sits on."""
    source = SITE_JS.read_text(encoding="utf-8")
    start = source.index(TEMPLATE_START) + len(TEMPLATE_START)
    end = source.index(TEMPLATE_END, start)
    return source[start:end], source.count("\n", 0, start) + 1


SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
OTHER = "0" * 40


class RefCheckerTest(unittest.TestCase):
    def problems(self, line: str) -> list[str]:
        return ref_problems(f"steps:\n  - {line}\n")

    def test_a_full_lowercase_sha_is_accepted_with_and_without_a_comment(self) -> None:
        for value in (
            f"actions/checkout@{SHA}",
            f"actions/checkout@{SHA} # v7.0.1",
            f"posture-sec/stellar-posture-watch@{OTHER}",
            f"owner/repo/sub/path@{SHA}",
        ):
            with self.subTest(value):
                self.assertEqual(self.problems(f"uses: {value}"), [])

    def test_a_local_path_is_accepted(self) -> None:
        for value in ("./", "./.github/actions/local", "./action"):
            with self.subTest(value):
                self.assertEqual(self.problems(f"uses: {value}"), [])

    def test_tags_branches_and_short_shas_are_rejected_by_name(self) -> None:
        for value in (
            "actions/checkout@v4",
            "actions/checkout@v7.0.1",
            "posture-sec/stellar-posture-watch@main",
            "actions/checkout@refs/heads/main",
            f"actions/checkout@{SHA[:7]}",
            f"actions/checkout@{SHA[:39]}",
            f"actions/checkout@{SHA}0",
            f"actions/checkout@{SHA.upper()}",
            "actions/checkout",
            "actions/checkout@",
            "actions/checkout@REPLACE-WITH-A-SHA-YOU-READ",
            "actions/checkout@${ref}",
        ):
            with self.subTest(value):
                problems = self.problems(f"uses: {value}")
                self.assertEqual(len(problems), 1)
                self.assertIn(f"uses: {value}", problems[0])

    def test_a_path_that_only_looks_local_is_rejected(self) -> None:
        for value in ("../action", ".github/actions/local", "/abs/path", "./a b"):
            with self.subTest(value):
                self.assertEqual(len(self.problems(f"uses: {value}")), 1)

    def test_a_first_line_offset_turns_template_lines_into_file_lines(self) -> None:
        problems = ref_problems("a: 1\n- uses: x/y@main\n", first_line=30, where="f.js:")
        self.assertEqual(problems, ["f.js:31: `uses: x/y@main` is not a 40 hex sha or ./ path"])

    def test_every_bad_line_is_reported_with_its_line_number(self) -> None:
        text = f"a: 1\n- uses: actions/checkout@v4\n- uses: x/y@{SHA}\n- uses: x/y@main\n"
        problems = ref_problems(text)
        self.assertEqual(len(problems), 2)
        self.assertTrue(problems[0].startswith("line 2:"))
        self.assertTrue(problems[1].startswith("line 4:"))

    def test_text_with_no_uses_line_has_no_problems_but_also_no_refs(self) -> None:
        self.assertEqual(ref_problems("name: x\n"), [])
        self.assertEqual(uses_refs("name: x\n"), [])


class SiteBuilderPinsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.yaml, self.first_line = builder_yaml()

    def test_the_template_has_exactly_the_two_uses_lines_the_page_documents(self) -> None:
        names = [reference.split("@")[0] for _, reference, _ in uses_refs(self.yaml)]
        self.assertEqual(names, ["actions/checkout", "posture-sec/stellar-posture-watch"])

    def test_every_uses_line_is_a_full_sha_or_a_local_path(self) -> None:
        problems = ref_problems(self.yaml, self.first_line, f"{SITE_JS.relative_to(ROOT)}:")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_checkout_is_pinned_to_the_sha_the_example_workflow_uses_with_its_comment(self) -> None:
        example = {
            reference.split("@")[0]: (reference, comment)
            for _, reference, comment in uses_refs(EXAMPLE.read_text(encoding="utf-8"))
        }
        builder = {
            reference.split("@")[0]: (reference, comment)
            for _, reference, comment in uses_refs(self.yaml)
        }
        self.assertEqual(builder["actions/checkout"], example["actions/checkout"])
        self.assertEqual(builder["actions/checkout"][0], f"actions/checkout@{SHA}")
        self.assertRegex(builder["actions/checkout"][1], r"^v\d+\.\d+\.\d+$")

    def test_the_action_is_a_forty_hex_placeholder_and_not_a_branch(self) -> None:
        reference = dict((r.split("@")[0], r.split("@")[1]) for _, r, _ in uses_refs(self.yaml))[
            "posture-sec/stellar-posture-watch"
        ]
        self.assertRegex(reference, r"^[0-9a-f]{40}$")

    def test_a_comment_above_the_action_says_to_substitute_the_sha_that_was_read(self) -> None:
        lines = self.yaml.splitlines()
        index = next(i for i, line in enumerate(lines) if "stellar-posture-watch@" in line)
        block = []
        for line in reversed(lines[:index]):
            if not line.strip().startswith("#"):
                break
            block.insert(0, line.strip().lstrip("# ").strip())
        comment = " ".join(block)
        self.assertIn("Replace", comment)
        self.assertIn("full 40-character commit sha", comment)
        self.assertIn("read before using", comment)
        self.assertIn("placeholder", comment)

    def test_the_template_still_carries_the_inputs_it_interpolates(self) -> None:
        # A guard against the extraction cutting the template short: the last step's inputs
        # must be inside what was read.
        self.assertIn("github-token:", self.yaml)
        self.assertIn("gauge-ref:", self.yaml)

    def test_the_emitted_yaml_has_no_em_dash(self) -> None:
        self.assertNotIn("\u2014", self.yaml)
        self.assertNotIn("\u2014", Path(__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
