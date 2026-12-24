#!/usr/bin/env bash
# Fails when a pull request changes files without updating ROADMAP.md in the
# same change, or updates it while leaving the "Last updated" line untouched.
#
# Usage: scripts/check_roadmap_touched.sh [base-ref]   (default: $GITHUB_BASE_REF or main)
set -euo pipefail

base="${1:-${GITHUB_BASE_REF:-main}}"
cd "$(git rev-parse --show-toplevel)"

if ! git rev-parse --verify --quiet "${base}^{commit}" >/dev/null; then
  echo "check_roadmap_touched: base ref '${base}' is not available; fetch it before running" >&2
  exit 1
fi

changed="$(git diff --name-only "${base}...HEAD")"

if [ -z "${changed}" ]; then
  echo "check_roadmap_touched: nothing changed against ${base}, nothing to enforce"
  exit 0
fi

if ! printf '%s\n' "${changed}" | grep -qx 'ROADMAP.md'; then
  echo "check_roadmap_touched: ROADMAP.md must be updated in the same pull request." >&2
  echo "Files changed:" >&2
  printf '%s\n' "${changed}" | sed 's/^/  /' >&2
  exit 1
fi

# The first pull request in a repository has no ROADMAP.md on its base. Reading the old
# line then is expected to fail, so the fatal text stays out of a passing run's output.
old_line="$(git show "${base}:ROADMAP.md" 2>/dev/null | grep -m1 '^Last updated:' || true)"
new_line="$(grep -m1 '^Last updated:' ROADMAP.md || true)"

if [ -z "${new_line}" ]; then
  echo "check_roadmap_touched: ROADMAP.md has no 'Last updated' line." >&2
  exit 1
fi

if [ "${old_line}" = "${new_line}" ]; then
  echo "check_roadmap_touched: ROADMAP.md changed but 'Last updated' did not." >&2
  echo "  ${new_line}" >&2
  exit 1
fi

# A change to a task checkbox is a claim that work moved. The changelog in section 8 is
# the dated account of what moved; a bumped timestamp alone does not say what happened.
roadmap_diff="$(git diff --unified=0 "${base}...HEAD" -- ROADMAP.md)"
if printf '%s\n' "${roadmap_diff}" | grep -Eq '^[+-][[:space:]]*- \[[ x~]\] \*\*[0-9]+\.[0-9]+\*\*' \
  && ! printf '%s\n' "${roadmap_diff}" | grep -Eq '^\+[[:space:]]*\|[[:space:]]*20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]'; then
  echo "check_roadmap_touched: ROADMAP.md changes a task checkbox but adds no changelog row starting '| YYYY-MM-DD |'." >&2
  exit 1
fi

echo "check_roadmap_touched: ${new_line}"
