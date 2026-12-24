#!/usr/bin/env python3
"""Map every in-scope bullet in `SECURITY.md` to the tests that prove it (issue #140).

`SECURITY.md` invites reports about eight classes of refusal. Until this module nothing
mapped a bullet to a test, so a regression could survive a green suite and a reader could
not tell which class had a case and which was prose only.

The table here is the index. It holds:

1. One row per bullet under `## What is in scope`, with the bullet's text.
2. One or more `unittest` test ids that exercise the claim, each of which must resolve
   through `unittest.defaultTestLoader`.
3. The fixture or source file each row reads, each of which must exist.

The case count in `SECURITY.md` must equal the number of distinct test ids in the table,
and the sentence must name this file as the index. The count is derived from the table,
never from the total suite size, so adding or removing a mapped test cannot leave the
document stale.
"""

from __future__ import annotations

import re
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECURITY = ROOT / "SECURITY.md"


@dataclass(frozen=True, slots=True)
class Claim:
    claim: str
    tests: tuple[str, ...]
    fixtures: tuple[str, ...]


CLAIMS: tuple[Claim, ...] = (
    Claim(
        claim="An input that reaches a shell, a URL or an argument unsanitized.",
        tests=(
            "test_action_token_masking.TestActionTokenMasking.test_first_step_is_token_masking",
            "test_check_action_token_binding.TokenBinding.test_the_shipped_file_needs_no_exemption",
            "test_sync_issue.TestArgumentGuards.test_a_label_that_could_reshape_the_url_is_refused",
        ),
        fixtures=("action.yml", "scripts/sync_issue.py"),
    ),
    Claim(
        claim=(
            "A string from the report, the policy file or the chain that produces live markup, "
            "a working link, or a real mention in the issue body."
        ),
        tests=(
            "test_render_report.TestHostileStrings.test_a_home_domain_of_markup_is_escaped",
            "test_render_report.TestHostileStrings.test_mentions_in_chain_fields_cannot_notify_anyone",
            "test_render_report.TestEscapeMatrix.test_a_link_cannot_open",
            "test_escape_bidi.TestEscapeBidi.test_markdown_escape_still_applied_after_strip",
        ),
        fixtures=("tests/fixtures/report-hostile-strings.json",),
    ),
    Claim(
        claim=(
            "A refusal that does not refuse: a non-sha `gauge-ref` accepted, a `M...` or `C...` "
            "address accepted, a seed-shaped value that reaches a log whole, a report missing a "
            "load-bearing field that renders anyway, an exit code that disagrees with the run "
            "and is not caught."
        ),
        tests=(
            "test_validate_inputs.TestRefPin."
            "test_seven_characters_is_refused_because_it_is_resolvable_but_not_pinned",
            "test_validate_inputs.TestPolicyFile.test_a_muxed_address_gets_its_own_message",
            "test_validate_inputs.TestPolicyFile.test_a_contract_address_gets_its_own_message",
            "test_validate_inputs.TestPolicyFile.test_the_seed_never_appears_in_the_refusal_text",
            "test_validate_inputs.TestPolicyFile."
            "test_a_live_seed_hidden_in_a_comment_is_caught_before_the_build",
            "test_render_report.TestRefusals.test_a_missing_field",
            "test_render_report.TestRefusals.test_an_exit_code_that_disagrees_with_the_report",
        ),
        fixtures=("tests/fixtures/report-clean.json", "tests/fixtures/report-findings.json"),
    ),
    Claim(
        claim=(
            "The report or Gauge's stderr appearing in the step log or in an artifact uploaded "
            "on success."
        ),
        tests=(
            "test_workflows_artifact_scope.TestUploadCondition.test_condition_is_the_two_audit_codes",
            "test_workflows_artifact_scope.TestUploadCondition.test_failure_is_not_part_of_the_condition",
            "test_render_report.TestHostileStrings.test_the_report_body_is_never_printed_to_stdout",
        ),
        fixtures=("action.yml",),
    ),
    Claim(
        claim=(
            "A body sent to a host that was not named by `api_base()`, a redirect followed, or "
            "a retry loop with no bound."
        ),
        tests=(
            "test_sync_issue.TestApiBaseUrl.test_plain_http_is_refused_because_a_token_rides_on_it",
            "test_sync_issue.TestRealTransport.test_a_redirect_is_refused_rather_than_followed",
            "test_sync_issue.TestRetryPolicy.test_the_backoff_is_bounded",
        ),
        fixtures=("scripts/sync_issue.py",),
    ),
    Claim(
        claim=(
            "A change that makes a schedule fail on findings by default, or makes exit 2 and "
            "exit 3 pass, since both turn a control into noise (`ROADMAP.md` D-05)."
        ),
        tests=(
            "test_action_exit_codes.TestExitCodeMapping.test_the_table",
            "test_action_exit_codes.TestExitCodeMapping.test_twelve_rows_cover_six_exits_and_both_flags",
            "test_workflows_exit3_probe.TestWorkflowsExit3Probe.test_claim_1_outcome_failure",
        ),
        fixtures=("action.yml", ".github/workflows/self-check.yml"),
    ),
    Claim(
        claim=(
            "A workflow step in this repository that a pull request can edit and then have "
            "executed with the pull request's own inputs."
        ),
        tests=(
            "test_action_event_guard.TestActionEventGuard.test_guard_step_precedes_checkout",
            "test_action_event_guard.TestActionEventGuard.test_guard_script_event_matrix",
            "test_self_check_permissions.TestSelfCheckPermissions.test_permissions_are_read_only",
            "test_workflows_local_vs_pinned.TestWorkflowsLocalVsPinned.test_watch_workflow_is_local",
        ),
        fixtures=(
            "action.yml",
            ".github/workflows/self-check.yml",
            ".github/workflows/watch.yml",
        ),
    ),
    Claim(
        claim="An action in any workflow here pinned by tag rather than by commit sha.",
        tests=(
            "test_workflows_pins.TestWorkflowPins.test_all_shipped_workflow_uses_are_pinned_or_local",
            "test_workflows_pins.TestWorkflowPins."
            "test_floating_and_uncommented_mutations_report_file_and_line",
        ),
        fixtures=(".github/workflows/ci.yml",),
    ),
)


def normalise(text: str) -> str:
    return " ".join(text.split())


def scope_bullets(text: str) -> list[str]:
    """The bullet texts under `## What is in scope`, whitespace-normalised."""
    try:
        section = text.split("## What is in scope", 1)[1].split("\n## ", 1)[0]
    except IndexError as exc:
        raise AssertionError("SECURITY.md has no `## What is in scope` section") from exc
    bullets: list[str] = []
    current: list[str] = []

    def flush() -> None:
        nonlocal current
        if current:
            bullets.append(normalise(" ".join(current)))
            current = []

    for line in section.splitlines():
        if line.startswith("- "):
            flush()
            current = [line[2:]]
        elif current and line[:1] in {" ", "\t"}:
            current.append(line)
        elif not line.strip():
            flush()
    flush()
    return bullets


def suite_test_ids() -> set[str]:
    """Every test id `unittest.defaultTestLoader` discovers in this repository's suite."""
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
    found: set[str] = set()

    def walk(node: unittest.TestSuite) -> None:
        for item in node:
            if isinstance(item, unittest.TestSuite):
                walk(item)
            else:
                found.add(item.id())

    walk(suite)
    return found


def missing_test_ids(ids: tuple[str, ...] | list[str], known: set[str]) -> list[str]:
    return [test_id for test_id in ids if test_id not in known]


def security_count_sentence(text: str) -> str:
    for paragraph in re.split(r"\n\s*\n", text):
        if "tests/test_security_claims.py" in paragraph:
            return normalise(paragraph)
    raise AssertionError("SECURITY.md does not mention tests/test_security_claims.py")


class TestSecurityClaims(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SECURITY.read_text(encoding="utf-8")
        cls.known_ids = suite_test_ids()

    def test_every_in_scope_bullet_has_exactly_one_row(self) -> None:
        bullets = set(scope_bullets(self.text))
        self.assertEqual(len(bullets), 8, f"expected eight in-scope bullets, found {len(bullets)}")
        rows = {normalise(row.claim) for row in CLAIMS}
        self.assertEqual(len(rows), len(CLAIMS), "two rows carry the same claim text")
        self.assertEqual(
            sorted(bullets - rows),
            [],
            "in-scope bullets with no row in tests/test_security_claims.py",
        )
        self.assertEqual(
            sorted(rows - bullets),
            [],
            "rows in tests/test_security_claims.py that match no in-scope bullet",
        )

    def test_every_row_names_a_test_and_an_existing_fixture(self) -> None:
        for index, row in enumerate(CLAIMS, 1):
            with self.subTest(row=index, claim=row.claim[:60]):
                self.assertTrue(row.tests, "row has no test id")
                self.assertTrue(row.fixtures, "row has no fixture")
                for fixture in row.fixtures:
                    self.assertTrue(
                        (ROOT / fixture).exists(), f"fixture {fixture!r} does not exist"
                    )

    def test_every_test_id_exists_in_the_suite(self) -> None:
        all_ids = [test_id for row in CLAIMS for test_id in row.tests]
        missing = missing_test_ids(all_ids, self.known_ids)
        self.assertEqual(
            missing,
            [],
            "test ids in the security claim table that the loader cannot find: "
            + ", ".join(missing),
        )

    def test_a_renamed_test_id_is_reported(self) -> None:
        all_ids = [test_id for row in CLAIMS for test_id in row.tests]
        renamed = missing_test_ids(
            [*all_ids, "test_render_report.TestHostileStrings.test_renamed"], self.known_ids
        )
        self.assertEqual(renamed, ["test_render_report.TestHostileStrings.test_renamed"])

    def test_the_security_sentence_names_the_index_and_its_count(self) -> None:
        sentence = security_count_sentence(self.text)
        self.assertIn("index", sentence.lower())
        self.assertIn("tests/test_security_claims.py", sentence)
        counts = re.findall(r"\b(\d+) cases\b", sentence)
        self.assertEqual(len(counts), 1, f"expected one case count in the sentence, got {counts}")
        distinct = {test_id for row in CLAIMS for test_id in row.tests}
        self.assertEqual(
            int(counts[0]),
            len(distinct),
            f"SECURITY.md says {counts[0]} cases but the table indexes {len(distinct)} test ids",
        )


if __name__ == "__main__":
    unittest.main()
