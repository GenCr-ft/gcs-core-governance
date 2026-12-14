---
docId: GOV-PROG-403
title: WI-403 progress — node26 pin
issue-id: GenCr-ft/gcs-core-governance#403
status: in_progress
---

# [CODE] WI-403 progress — evidence ledger

Evidence for GenCr-ft/gcs-core-governance#403, in the order it was produced.

Baseline (origin/main 91651c9, Node 26.13.0): `bash test.sh` 3 verifiers pass; `python3 -m pytest tests -q` 16 passed;
contract checker `RESULT: PASS`, `--self-test` `SELF-TEST: PASS`.

## Red

Each red run is committed as `evidence/red-403.<n>.md` (pytest, failing for the stated reason):
1 verifier module absent (19 failed); 2 CLI and `--self-test` absent (5 failed);
3 repo pins still Node 20 (2 failed); 4 S12/S13 and pin paths absent from the contract (3 failed);
5 `test.sh` does not run the verifier (1 failed).

## Green

After cycle 5: `python3 -m pytest tests -q` 47 passed; `bash test.sh` passes with the new check;
contract checker `RESULT: PASS`, `--self-test` `SELF-TEST: PASS` with the three new mutations
(S12 removed, S13 removed, pin file removed from both paths).

## Verification

- Consumer proof (AC-1): `get_ssot_tool_version nodejs` from gcd-onboarding-scripts origin/main returns 26.13.0 on this branch's file.
- Unchanged lines (AC-1/2): `git diff origin/main -- tooling/ssot` shows only the nodejs line, the node image line and header comments changed.
