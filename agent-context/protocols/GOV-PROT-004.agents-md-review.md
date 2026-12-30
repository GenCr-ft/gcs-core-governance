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

## Step 1 Update the Clones

This block only fast-forwards `main`. It never switches branch, and it leaves a clone it cannot fast-forward as it is.

Updating `gcs-plt-gemop` also runs its `post-merge` hook. Like any pull of that repo, it changes the hooks, skills and agents of every session in this workspace. If a running session must not change now, run step 1 later.

```bash
bash <<'SH'
for g in */.git .[!.]*/.git; do
  [ -d "$g" ] || continue
  r=${g%/.git}
  if ! git -C "$r" fetch --quiet origin; then echo "NOT UPDATED $r: fetch failed"
  elif [ "$(git -C "$r" branch --show-current)" != main ]; then echo "NOT UPDATED $r: not on main"
  elif ! git -C "$r" merge --ff-only --quiet origin/main; then echo "NOT UPDATED $r: cannot fast-forward"
  fi
done
SH
```

- `fetch failed`: the repo is not checked.
- `not on main` or `cannot fast-forward`: leave the clone alone, it may be someone's work. Step 3 still works, since it reads `origin/main`. Step 2 reports the repo as unverified if its `AGENTS.md` differs.

Then find the repos with no clone. The scan sees only what is cloned, so it cannot report these.

```bash
bash <<'SH'
grep -oE '\]\([^)]+/AGENTS\.md\)' AGENTS.md | sed -E 's/^\]\((.+)\/AGENTS\.md\)$/\1/' | sort -u |
while read -r r; do [ -d "$r/.git" ] || echo "NOT CLONED $r"; done
SH
```

## Step 2 Scan Against the Templates

The two variables make the scan read this workspace and this clone's templates. Without them it may read another copy.

```bash
bash <<'SH'
if ! git -C gcs-plt-gemop diff --quiet origin/main -- templates tools; then
  echo "STOP gcs-plt-gemop: templates or tools differ from origin/main"; exit 1
fi
mkdir -p .agent-scratch
GFT_WORKSPACE="$PWD" GFT_SSOT_GEMOP_PATH="$PWD/gcs-plt-gemop" gft drift scan --json > .agent-scratch/agents-md-review.json
echo "scan exit $?"
SH
```

- `STOP`, or `gcs-plt-gemop: fetch failed` in step 1: do not use a scan result. Get that clone onto an up-to-date `main` first.
- Otherwise read `ok`, and `fleet_checked`, `findings` and `unverified` from `data`.

## Step 3 Compare With the Code

Do this for each repo. Read every file at `origin/main`, never from the working tree: `git -C <repo> show origin/main:AGENTS.md`, `git -C <repo> show origin/main:package.json`, and `git -C <repo> ls-tree --name-only origin/main` to see which exist.

| Check | Compare with |
|---|---|
| Stack | Languages, frameworks and versions against `package.json`, `pyproject.toml`, `Cargo.toml`, `rust-toolchain.toml`, `project.godot`, `*.tofu`/`*.tf`, whichever exist |
| Commands | Each script exists, each `npm run` name is in `package.json`, each flag appears in the script that receives it. The commands are not executed |
| Paths | The block below, then a read of the file for what the block cannot see |

```bash
bash <<'SH'
for g in */.git .[!.]*/.git; do
  [ -d "$g" ] || continue
  r=${g%/.git}
  git -C "$r" rev-parse -q --verify "origin/main^{commit}" >/dev/null || { echo "$r: origin/main not found"; continue; }
  git -C "$r" cat-file -e origin/main:AGENTS.md 2>/dev/null || { echo "$r: no AGENTS.md on origin/main"; continue; }
  git -C "$r" show origin/main:AGENTS.md | grep -oE '`[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*/?`' | tr -d '`' | grep / | sort -u |
  while read -r p; do git -C "$r" cat-file -e "origin/main:${p%/}" 2>/dev/null || echo "$r: $p"; done
done
SH
```

Only repos in scope count. The other lines are ignored.

- `no AGENTS.md on origin/main` is always a difference.
- `origin/main not found` means the repo is not checked.
- Every other line is a candidate, not a finding: branch patterns (`feat/`), build output (`dist/`), submodule content and paths in another repo also appear. `relay` confirms each one before calling it a difference.

An empty output does not mean the paths are right. The block sees only text in single backticks that contains a `/`: not root files such as `Cargo.toml`, link targets, or paths inside code blocks and directory trees.

## Step 4 Record the Results

Post one results comment on the monthly issue. Each repo in scope gets a row with its state and whether step 3 was done.

| State | When |
|---|---|
| Clean | Judged by the scan with no finding, and step 3 found no difference |
| Different | The scan or step 3 found a difference, or the repo has no `AGENTS.md` on `origin/main` (the scan lists that case under `unverified`). Needs an issue link |
| Not checked | Not cloned, fetch failed, `origin/main` not found, or listed as `unverified` by the scan. Needs the reason. Never written as clean |

- A repo can be both different and not checked, for example when the scan could not judge it but step 3 found a wrong path. Write both.
- A repo that only the scan could not judge still gets step 3.
- Add a `<workspace>` row for the workspace's own `AGENTS.md` and `CLAUDE.md`. It is always present and judged by the scan only.

The scan result decides whether the month may close.

| `gft drift scan --json` | Meaning | Month |
|---|---|---|
| Exit 0, `ok` is true | No finding among the repos compared. `unverified` may still list repos | May close once the conditions below hold |
| Exit 1, `ok` is true, `fleet_checked` above 0 | Findings. `unverified` may still list repos | May close once the conditions below hold |
| Exit 1, `ok` is true, `fleet_checked` at 0 | No repo was compared. The findings are about the workspace files | Stays open |
| Exit 5 | Nothing was compared | Stays open. Every repo is not checked |
| Any other exit, or exit 1 without `ok` true in the JSON | The scan failed | Stays open. Every repo is not checked |

### An issue for each difference

Search open issues first and link an existing one. A new issue needs a human's direction, as section 9 of the workspace `AGENTS.md` requires: `relay` asks the Studio Lead on the monthly issue, then creates it with `gft --directed-by <owner/repo#N> issue create`. The month stays open meanwhile. One issue may cover several repos.

### The monthly issue

- The scheduled job opens it. If none is open for the month, `relay` asks the Studio Lead to direct its creation.
- If last month's issue is still open, it is finished first and no second one is opened. The results comment names both months and says the earlier one was late.

## Closing Condition

`relay` closes the monthly issue when all five hold:

1. At least one repo was both fetched in step 1 and compared by the scan (`fleet_checked` above 0). A repo whose fetch failed does not count: the scan compares its old copy.
2. Step 3 was done for every repo in scope that is cloned, was fetched and has an `AGENTS.md` on `origin/main`. Lack of time is not a reason to skip one: the month stays open.
3. Every difference links an issue, existing or new. An issue already closed by its fix counts.
4. Every repo not checked is listed with its reason.
5. Every repo in scope has a row in the results comment.
