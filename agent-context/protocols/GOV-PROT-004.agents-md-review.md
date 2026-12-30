---
docId: GOV-PROT-004
title: AGENTS.md Monthly Review Protocol
version: 1.0.0
authors: [Governance Crew]
metadata:
  lifecycle-stage: approved
  scope: studio
  domain: governance
  doc-type: protocol
  intended-audience: [ai-agents]
  security-classification: l2_confidential
---
# AGENTS.md Monthly Review Protocol

An `AGENTS.md` that no longer matches its repo misleads every agent that reads it. This review finds the differences once a month and gives each one an issue.

## Rule at a Glance

| Item | Value |
|---|---|
| Cadence | Once per calendar month, done by the last day of that month |
| Owner | `relay` |
| Record | One open review issue in `gcs-plt-tools`, with one results comment per review |
| Repos in scope | Every repo linked in section 2, "Repo Index", of the workspace `AGENTS.md` |
| Content compared | `origin/main` of each repo, never a branch |
| Source | This document is its own source: `config-engines/` holds no such rule |

Run every command below from the workspace root.
