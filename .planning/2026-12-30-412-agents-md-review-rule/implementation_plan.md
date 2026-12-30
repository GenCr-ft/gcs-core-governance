# Plan: the monthly `AGENTS.md` review rule

Work item: <https://github.com/GenCr-ft/gcs-core-governance/issues/412>. Design: <https://github.com/GenCr-ft/gcs-core-governance/issues/413>.
Revision 2, 2026-12-30: after the first review of the implementation issue, two tests are added (18 at that point), three are made stricter, and the plan folder is listed. The rule itself is unchanged.
Revision 3, 2026-12-30: after the second review, two more tests are added (20 in total), two are made stricter, and the monthly-issue rules of the design are named. The rule itself is unchanged.
Workspace: `studio-gencraft`. Its status page (last verified 2026-11-24) lists no blocker for this work.

## Files

| File | Its job in this change |
|---|---|
| `agent-context/protocols/GOV-PROT-004.agents-md-review.md` | New. The rule: cadence, owner, steps, closing condition. At most 200 lines |
| `agent-context/README.md` | One new row at the end of "Navigation — Protocol Questions" |
| `tests/test_agents_md_review_protocol.py` | New. Checks the rule's values and runs its shell blocks |
| `CHANGELOG.md` | One line under `[Unreleased]`, `### Added`, at most 200 characters |
| `.planning/2026-12-30-412-agents-md-review-rule/` | New. This plan and its progress notes |

## Fixed values

- Cadence: monthly, done by the last day of the month. Owner: `relay`.
- Record: one open review issue in `gcs-plt-tools`, one results comment per review.
- Scope: the repos linked in section 2 of the workspace `AGENTS.md`, compared at `origin/main`.
- Source: the document says it is its own source, because `config-engines/` holds no such rule.
- States: `Clean`, `Different`, `Not checked`.
- The section titles, shell blocks, tables and closing condition are those of the design, with the four changes below.
- Test command, called `T` below: `python3 -m pytest tests/test_agents_md_review_protocol.py -q`

## Changes to the design text

Four minor points from the second design review, applied when the document is written:

1. **Results row:** each repo's row also says whether step 3 was done, so the closing condition can be checked from the comment.
2. **Path block:** before the `AGENTS.md` test, one more line: `git -C "$r" rev-parse -q --verify "origin/main^{commit}" >/dev/null || { echo "$r: origin/main not found"; continue; }`. Such a repo is `Not checked`, and only repos in scope count.
3. **Scan-result table:** the row for exit 1 with `fleet_checked` above 0 says "May close once the conditions below hold", like the exit 0 row.
4. **`<workspace>` row:** always present, judged by the scan only.

## Tasks

### Task 1: the rule exists and can be found (AC-1)

- **Files:** the document (frontmatter, "Rule at a Glance"), the README row, the test file.
- **Consumes / Produces:** produces `doc() -> str` (asserts that the file exists, then returns its text) and `section(title: str) -> str` (asserts that the heading exists, then returns its text).
- **Red:** `T` fails on the assertion `GOV-PROT-004.agents-md-review.md is missing`.
  - `test_glance_states_cadence_owner_record_scope`: the section holds "Once per calendar month", "last day", `relay`, `gcs-plt-tools` and `origin/main`, and says that the document is its own source.
  - `test_readme_links_the_rule`: the README holds `](protocols/GOV-PROT-004.agents-md-review.md)`.
  - `test_document_is_at_most_200_lines`.
- **Green:** the frontmatter, the "Rule at a Glance" table and the README row.
- **Check:** `T` prints `3 passed`.

### Task 2: the steps work as written (AC-2)

- **Files:** the document (Steps 1 to 3), the test file.
- **Consumes / Produces:** consumes `section`. Produces `run_block(title, n, cwd, env=None)`, which runs the n-th `bash` block of a section in a temporary workspace.
- **Red:** `T` fails on the assertion `section 'Step 1 Update the Clones' is missing`.
  - `test_update_block_reports_and_leaves_alone`: with four clones, prints `fetch failed`, `not on main` and `cannot fast-forward` for the three bad ones, and their `HEAD` does not move. The clean clone reaches `origin/main` and is not printed.
  - `test_not_cloned_block_names_the_missing_repo`: prints only `NOT CLONED missing`.
  - `test_scan_block_keeps_the_exit_code`: with a stub `gft` that exits 0, 1, then 5, prints `scan exit 0`, `scan exit 1`, `scan exit 5`, and saves the JSON. The stub sees `GFT_WORKSPACE` and `GFT_SSOT_GEMOP_PATH` set to the temporary workspace.
  - `test_scan_block_stops_on_stale_templates`: with a changed file under `gcs-plt-gemop/templates`, prints `STOP` and never calls the stub.
  - `test_failed_gemop_fetch_forbids_the_scan`: the text of Step 2 names both `STOP` and `gcs-plt-gemop: fetch failed`, and says "do not use a scan result".
  - `test_path_block_reads_origin_main`: prints the wrong path, not the right one, even when the working tree differs from `origin/main`. Prints `no AGENTS.md on origin/main` for a repo without one, and `origin/main not found` for a clone without that branch.
  - `test_code_comparison_covers_stack_commands_paths`: the Step 3 table has these three rows.
- **Green:** Steps 1 to 3 of the design.
- **Check:** `T` prints `10 passed`.

### Task 3: differences and unchecked repos are never lost (AC-3, AC-4)

- **Files:** the document (Step 4 with the state and scan-result tables, "Closing Condition"), the test file.
- **Consumes / Produces:** consumes `section`. Produces nothing for later tasks.
- **Red:** `T` fails on the assertion `section 'Step 4 Record the Results' is missing`.
  - `test_difference_needs_an_issue_link`: the `Different` row says "Needs an issue link", and the closing condition requires an issue for every difference, existing or new.
  - `test_missing_agents_md_is_different`: the `Different` row names a repo with no `AGENTS.md` on `origin/main`.
  - `test_closing_requires_the_code_comparison`: the closing condition requires step 3 for every repo that is cloned, fetched and has an `AGENTS.md`, and the `Not checked` row does not offer a skipped comparison as a reason.
  - `test_closing_condition_has_its_five_parts`: the section has five numbered items: `fleet_checked` above 0; step 3 done; an issue for every difference; every unchecked repo listed with its reason; a row for every repo in scope.
  - `test_not_checked_is_never_clean`: the `Not checked` row names "Not cloned", "fetch failed", `unverified` and a missing `origin/main`, and says "Never written as clean".
  - `test_month_stays_open_when_nothing_was_compared`: the rows for exit 5, for exit 1 with `fleet_checked` at 0, and for any other exit or missing `ok` all say "Stays open". The rows for exit 5 and for any other exit or missing `ok` also say "Every repo is not checked".
  - `test_findings_row_points_to_every_condition`: the rows for exit 0 and for exit 1 with `fleet_checked` above 0 both say "May close once the conditions below hold".
  - `test_results_row_states_step_3`: Step 4 asks each row to say whether step 3 was done, and asks for a `<workspace>` row, always present and judged by the scan only.
  - `test_new_issue_needs_human_direction`: Step 4 names `--directed-by` and the Studio Lead.
  - `test_monthly_issue_rules`: Step 4 says that, when no review issue is open for the month, `relay` asks the Studio Lead to direct its creation, and that a review issue still open from last month is finished first, with no second one opened.
- **Green:** Step 4, with "The monthly issue" paragraph of the design as its last part, and "Closing Condition" of the design.
- **Check:** `T` prints `20 passed`.

## Steps

| Step | Commit | Files | Command | Expected |
|---|---|---|---|---|
| 1 | `test(protocol): WI-412.1 — red: the rule states its values and is linked` | test file | `T` | exit 1, assertion "is missing" |
| 2 | `feat(protocol): WI-412.1 — green: add the rule and its README link` | document, README | `T` | `3 passed` |
| 3 | `test(protocol): WI-412.2 — red: the documented blocks run` | test file | `T` | exit 1, assertion "is missing" |
| 4 | `feat(protocol): WI-412.2 — green: add the update, scan and compare steps` | document | `T` | `10 passed` |
| 5 | `test(protocol): WI-412.3 — red: recording and closing rules` | test file | `T` | exit 1, assertion "is missing" |
| 6 | `feat(protocol): WI-412.3 — green: add the record step and closing condition` | document | `T` | `20 passed` |
| 7 | none | changed files | `./test.sh`, then `pre-commit run --files <the changed files>` | exit 0 for both |
| 8 | `docs(changelog): WI-412.4 — add the entry` | `CHANGELOG.md`, plan folder | Draft PR first, for its number | one line, at most 200 characters |

After step 8: the review-and-fix loop on the Draft PR, then the close gate. The Studio Lead merges.

## AC coverage

| AC | Tests |
|---|---|
| AC-1 | the three of task 1, the block tests of task 2 (steps), `test_closing_condition_has_its_five_parts` and `test_monthly_issue_rules` (closing condition and monthly issue) |
| AC-2 | the seven of task 2, `test_closing_requires_the_code_comparison` |
| AC-3 | `test_closing_condition_has_its_five_parts`, `test_findings_row_points_to_every_condition`, `test_difference_needs_an_issue_link`, `test_missing_agents_md_is_different`, `test_new_issue_needs_human_direction` |
| AC-4 | `test_closing_condition_has_its_five_parts`, `test_not_checked_is_never_clean`, `test_results_row_states_step_3`, `test_month_stays_open_when_nothing_was_compared`, `test_scan_block_keeps_the_exit_code` |

## Not in this change

- The scheduled job: <https://github.com/GenCr-ft/gcs-plt-tools/issues/2462>, after this merges.
- Fixing the drift that exists today: <https://github.com/GenCr-ft/gcs-plt-gemop/issues/1385> and <https://github.com/GenCr-ft/gcs-plt-gemop/issues/822>.
- Running pytest in this repo's CI. The tests run locally.
