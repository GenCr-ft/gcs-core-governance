---
docId: GOV-PLAN-403
title: WI-403 — node26 pin
issue-id: GenCr-ft/gcs-core-governance#403
status: complete
last_updated_date: '2026-12-14'
---

# [CODE] WI-403 — node26 pin

Implementation plan for GenCr-ft/gcs-core-governance#403 (design #404, IMPL #405).
Plan comment: <https://github.com/GenCr-ft/gcs-core-governance/issues/403#issuecomment-7709252184>

Pin Node 26.13.0 in `tooling/ssot/.tool-versions-gft` and `tooling/ssot/.docker-images-gft`,
and enforce their agreement with `scripts/verify_node_pin.py` (test.sh and the parity workflow).

## Phases

- [x] Cycle 1: verifier core, one must-fire test per rule and consumer edge case
- [x] Cycle 2: CLI, exit codes, script-relative defaults, `--self-test`
- [x] Cycle 3: flip the two pin files and their headers
- [x] Cycle 4: workflow steps S12/S13, contract checker STEPS, paths, mutations
- [x] Cycle 5: `test.sh` wiring and the CHANGELOG line
- [ ] Review rounds, evidence per AC, `gft wi close`
