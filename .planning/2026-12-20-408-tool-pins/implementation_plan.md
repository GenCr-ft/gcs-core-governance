---
issue-id: GenCr-ft/gcs-core-governance#408
status: in_progress
---

# Implementation plan — pins for the six preflight tools

Tier: `wi:lightweight` (set by the Studio Lead). Approach A from the approaches comment: a new `scripts/verify_tool_pins.py`, modelled on `scripts/verify_node_pin.py`.

## Tasks (one TDD cycle each; red, green, blue commits `WI-408.<n>`)

### Cycle 1 — `check()` rules (AC-3, AC-4)

- Files: `tests/test_verify_tool_pins.py` (red), `scripts/verify_tool_pins.py` (green).
- Rules, each reported with the tool name: `PIN_MISSING`, `PIN_DUPLICATE`, `PIN_FORMAT` (not byte-exact `<tool> X.Y.Z`: leading zero, non-ASCII digit, trailing space, CRLF, missing patch).
- Command: `python3 -m pytest tests/test_verify_tool_pins.py -q`
- Red prints failures (`ModuleNotFoundError`-style per-test failures, lazily loaded like `test_verify_node_pin.py`); green prints `N passed`.

### Cycle 2 — the pins and the header (AC-1, AC-2)

- Files: `tooling/ssot/.tool-versions-gft` (six lines: gitleaks 8.18.4, detect-secrets 1.5.0, shellcheck 0.10.0, markdownlint 0.45.0, gdformat 4.5.0, pre-commit 4.6.0; header consumer list names gcd-onboarding-scripts as installer and gft doctor as verifier, and says which package each version belongs to), test added to `tests/test_verify_tool_pins.py`.
- The existing Node check must still pass: `python3 scripts/verify_node_pin.py`.
- Command: `python3 -m pytest tests/test_verify_tool_pins.py tests/test_verify_node_pin.py -q`; prints `N passed`.

### Cycle 3 — CLI and `--self-test` (AC-3)

- Files: `scripts/verify_tool_pins.py`, tests for exit codes (0 pass, 1 violations, 2 unreadable file).
- `--self-test` proves every rule can fire, like `verify_node_pin.py --self-test`.
- Commands: `python3 scripts/verify_tool_pins.py` prints `PASS: ...`; `python3 scripts/verify_tool_pins.py --self-test` prints `DONE <n>`.

### Cycle 4 — workflow and contract (the CI wiring)

- Files: `.github/workflows/agent-context-parity.yml` (two steps S14 and S15, `scripts/verify_tool_pins.py` in both `paths` lists), `tests/check_parity_workflow_contract.py` (STEPS, the path lists, mutation cases), `tests/test_parity_workflow_contract.py`.
- Command: `python3 tests/check_parity_workflow_contract.py` and `python3 -m pytest tests/test_parity_workflow_contract.py -q`; print `PASS`/`N passed`.

### Cycle 5 — changelog and full suite

- Files: `CHANGELOG.md` (one line). Run `./test.sh` and `pre-commit run --files <changed files>`.

### Cycle 6 — `test.sh` runs the verifier (added during the build)

- Files: `test.sh` (two lines, as for `verify_node_pin.py`), a test in `tests/test_verify_tool_pins.py` that `test.sh` runs both. Not in the first plan; the Node pin check is wired the same way and the changelog line says "`test.sh`".
- Command: `python3 -m pytest tests/test_verify_tool_pins.py -q`; prints `N passed`.

### Cycle 7 — one rule per defect (adversary impl round 1, F1)

- AC-4 asks for a distinct rule per defect. The first build gave leading zero, non-ASCII digit and trailing space one shared `PIN_FORMAT`. Now `PIN_LEADING_ZERO`, `PIN_NON_ASCII` and `PIN_TRAILING_SPACE` are split out; `PIN_FORMAT` keeps the other shapes.
- Files: `tests/test_verify_tool_pins.py` (red), `scripts/verify_tool_pins.py` (green).
- Command: `python3 -m pytest tests/test_verify_tool_pins.py -q`; prints `N passed`.

## Risk register

- The workflow contract checker is strict (fixed STEPS, mutation tests): a missed path list fails C0. Mitigation: cycle 4 changes checker and workflow together and runs both.
- `get_ssot_tool_version` greps for the line start, the tool name and one space: names with a hyphen (`detect-secrets`, `pre-commit`) must match exactly one line; the verifier checks the exact name followed by one space.
- The pins are the revisions already used in pre-commit configs, except pre-commit (installed version).

## Rollback plan

Revert the PR. The pin lines are additive; nothing reads them until GenCr-ft/gcd-onboarding-scripts#460 lands, so a revert has no runtime effect. Once the installer reads these pins, a revert would leave it with empty versions: revert the installer first.

## Definition of done

AC-1 to AC-4 each have evidence; the contract checker, node pin check and new verifier pass in CI; CHANGELOG updated.
