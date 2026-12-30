"""WI-412: the monthly AGENTS.md review rule states its values, and its shell blocks work as written.

The blocks are taken out of the document and run in a temporary workspace, so the text and the
tested commands are the same bytes. Remotes are local repositories and `gft` is a stub.
"""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NAME = "GOV-PROT-004.agents-md-review.md"
DOC = ROOT / "agent-context" / "protocols" / NAME


def doc() -> str:
    assert DOC.is_file(), f"{NAME} is missing"
    return DOC.read_text(encoding="utf-8")


def section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", doc(), re.M | re.S)
    assert match, f"section '{title}' is missing"
    return match.group(1)


# --- Cycle 1: the rule exists and can be found (AC-1) ---


def test_glance_states_cadence_owner_record_scope():
    text = section("Rule at a Glance")
    for value in (
        "Once per calendar month",
        "last day",
        "`relay`",
        "`gcs-plt-tools`",
        "`origin/main`",
        "This document is its own source",
    ):
        assert value in text, f"{value!r} is not in Rule at a Glance"


def test_readme_links_the_rule():
    doc()
    readme = (ROOT / "agent-context" / "README.md").read_text(encoding="utf-8")
    assert f"](protocols/{NAME})" in readme


def test_document_is_at_most_200_lines():
    assert len(doc().splitlines()) <= 200


# --- Cycle 2: the steps work as written (AC-2) ---


def clean_env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GFT_"))}
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    # Git still reads the user's ignore file from these two when its config is off.
    env |= {"HOME": os.devnull, "XDG_CONFIG_HOME": os.devnull}
    for role in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{role}_NAME": "t", f"GIT_{role}_EMAIL": "t@example.invalid"}
    return env | extra


def git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), *args]
    return subprocess.run(
        cmd, env=clean_env(), check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "c")


def make_clone(tmp_path: Path, name: str, files: dict[str, str]) -> tuple[Path, Path]:
    """Return (remote, clone); the clone sits in the temporary workspace `ws`."""
    remote, clone = tmp_path / "remotes" / name, tmp_path / "ws" / name
    remote.mkdir(parents=True)
    git(remote, "init", "-q", "-b", "main")
    commit(remote, files)
    clone.parent.mkdir(exist_ok=True)
    git(tmp_path, "clone", "-q", str(remote), str(clone))
    return remote, clone


def run_block(title: str, n: int, cwd: Path, env: dict[str, str] | None = None):
    blocks = re.findall(r"^```bash\n(.*?)^```$", section(title), re.M | re.S)
    assert len(blocks) >= n, f"section '{title}' has no bash block {n}"
    return subprocess.run(
        ["bash", "-c", blocks[n - 1]],
        cwd=cwd,
        env=clean_env(**(env or {})),
        capture_output=True,
        text=True,
        timeout=60,
    )


def flat(title: str) -> str:
    return " ".join(section(title).split())


def row(title: str, start: str) -> str:
    rows = [ln for ln in section(title).splitlines() if ln.startswith(f"| {start}")]
    assert len(rows) == 1, f"{len(rows)} rows start with {start!r} in '{title}'"
    return rows[0]


STEP1 = "Step 1 Update the Clones"
STEP2 = "Step 2 Scan Against the Templates"
STEP3 = "Step 3 Compare With the Code"


def test_helpers_ignore_the_users_git_ignore_file(tmp_path, monkeypatch):
    ignore = tmp_path / "home" / ".config" / "git" / "ignore"
    ignore.parent.mkdir(parents=True)
    ignore.write_text("AGENTS.md\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "home" / ".config"))
    _, clone = make_clone(tmp_path, "repo", {"AGENTS.md": "1"})
    assert git(clone, "ls-files") == "AGENTS.md"


def test_update_step_states_the_gemop_side_effect():
    text = flat(STEP1)
    for value in (
        "Updating `gcs-plt-gemop` also runs its `post-merge` hook",
        "changes the hooks, skills and agents of every session in this workspace",
        "If a running session must not change now, run step 1 later",
    ):
        assert value in text, f"{value!r} is not in step 1"


def test_update_block_reports_and_leaves_alone(tmp_path):
    names = (".clean", "gone", "branch", "diverged")
    pairs = {n: make_clone(tmp_path, n, {"a": "1"}) for n in names}
    for remote, _ in pairs.values():
        commit(remote, {"a": "2"})
    clones = {n: clone for n, (_, clone) in pairs.items()}
    git(clones["gone"], "remote", "set-url", "origin", str(tmp_path / "nowhere"))
    git(clones["branch"], "switch", "-q", "-c", "work")
    commit(clones["diverged"], {"b": "local"})
    before = {n: git(c, "rev-parse", "HEAD") for n, c in clones.items()}

    out = run_block(STEP1, 1, tmp_path / "ws").stdout

    assert sorted(out.splitlines()) == [
        "NOT UPDATED branch: not on main",
        "NOT UPDATED diverged: cannot fast-forward",
        "NOT UPDATED gone: fetch failed",
    ]
    after = {n: git(c, "rev-parse", "HEAD") for n, c in clones.items()}
    assert after[".clean"] == git(pairs[".clean"][0], "rev-parse", "HEAD")
    assert after[".clean"] != before[".clean"]
    for name in ("gone", "branch", "diverged"):
        assert after[name] == before[name], f"{name} moved"
    assert git(clones["branch"], "branch", "--show-current") == "work"


def test_not_cloned_block_names_the_missing_repo(tmp_path):
    make_clone(tmp_path, "present", {"a": "1"})
    make_clone(tmp_path, ".github", {"a": "1"})
    links = "".join(
        f"| `{n}` | [→]({n}/AGENTS.md) |\n" for n in ("present", ".github", "missing")
    )
    (tmp_path / "ws" / "AGENTS.md").write_text(links, encoding="utf-8")
    assert run_block(STEP1, 2, tmp_path / "ws").stdout == "NOT CLONED missing\n"


def stub_gft(tmp_path: Path) -> tuple[dict[str, str], Path]:
    """A `gft` that logs its call, prints JSON and exits with $STUB_EXIT."""
    log, stub = tmp_path / "gft.log", tmp_path / "bin" / "gft"
    stub.parent.mkdir()
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'echo "$* $GFT_WORKSPACE $GFT_SSOT_GEMOP_PATH" >> "$STUB_LOG"\n'
        'echo "{\\"exit\\": $STUB_EXIT}"\n'
        'exit "$STUB_EXIT"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    path = f"{stub.parent}{os.pathsep}{os.environ['PATH']}"
    return {"PATH": path, "STUB_LOG": str(log)}, log


def test_scan_block_keeps_the_exit_code(tmp_path):
    make_clone(tmp_path, "gcs-plt-gemop", {"templates/t": "1", "tools/t": "1"})
    env, log = stub_gft(tmp_path)
    ws = tmp_path / "ws"
    for code in ("0", "1", "5"):
        out = run_block(STEP2, 1, ws, env | {"STUB_EXIT": code}).stdout
        assert out == f"scan exit {code}\n"
        saved = (ws / ".agent-scratch" / "agents-md-review.json").read_text()
        assert json.loads(saved) == {"exit": int(code)}
    call = f"drift scan --json {ws} {ws / 'gcs-plt-gemop'}"
    assert log.read_text().splitlines() == [call] * 3


@pytest.mark.parametrize("folder", ["templates", "tools"])
@pytest.mark.parametrize("state", ["edited", "behind"])
def test_scan_block_stops_on_stale_templates(tmp_path, state, folder):
    remote, clone = make_clone(
        tmp_path, "gcs-plt-gemop", {"templates/t": "1", "tools/t": "1"}
    )
    if state == "edited":
        (clone / folder / "t").write_text("changed", encoding="utf-8")
    else:
        commit(remote, {f"{folder}/t": "2"})
        git(clone, "fetch", "-q", "origin")
        assert git(clone, "status", "--porcelain") == ""
    env, log = stub_gft(tmp_path)
    done = run_block(STEP2, 1, tmp_path / "ws", env | {"STUB_EXIT": "0"})
    assert done.stdout.startswith("STOP gcs-plt-gemop"), done
    assert done.returncode == 1
    assert not log.exists(), "the scan ran on stale templates"


def test_failed_gemop_fetch_forbids_the_scan():
    lines = [
        ln for ln in section(STEP2).splitlines() if "do not use a scan result" in ln
    ]
    assert len(lines) == 1
    assert "`STOP`" in lines[0]
    assert "`gcs-plt-gemop: fetch failed`" in lines[0]


def test_path_block_reads_origin_main(tmp_path):
    _, repo = make_clone(
        tmp_path,
        "repo",
        {"AGENTS.md": "`src/ok/` and `src/gone.ts`\n", "src/ok/f": "1"},
    )
    (repo / "src" / "ok" / "f").unlink()
    (repo / "src" / "gone.ts").write_text("only here", encoding="utf-8")
    (repo / "AGENTS.md").write_text("`other/path`\n", encoding="utf-8")
    make_clone(tmp_path, "bare", {"a": "1"})
    _, nomain = make_clone(tmp_path, "nomain", {"AGENTS.md": "`x/y`\n"})
    git(nomain, "update-ref", "-d", "refs/remotes/origin/main")

    out = run_block(STEP3, 1, tmp_path / "ws").stdout

    assert sorted(out.splitlines()) == [
        "bare: no AGENTS.md on origin/main",
        "nomain: origin/main not found",
        "repo: src/gone.ts",
    ]


@pytest.mark.parametrize(
    ("check", "values"),
    [
        ("Stack", ("frameworks and versions", "`package.json`", "`Cargo.toml`")),
        (
            "Commands",
            (
                "Each script exists",
                "each `npm run` name is in `package.json`",
                "each flag appears in the script that receives it",
                "The commands are not executed",
            ),
        ),
        ("Paths", ("The block below, then a read of the file",)),
    ],
)
def test_code_comparison_covers_stack_commands_paths(check, values):
    text = row(STEP3, f"{check} |")
    for value in values:
        assert value in text, f"{value!r} is not in the {check} row"


# --- Cycle 3: differences and unchecked repos are never lost (AC-3, AC-4) ---

STEP4 = "Step 4 Record the Results"
CLOSING = "Closing Condition"
MAY_CLOSE = "May close once the conditions below hold"
UNCOMPARED = ("Exit 5 |", "Any other exit, or exit 1 without `ok` true")


def conditions() -> list[str]:
    return re.findall(r"^\d+\. (.+)$", section(CLOSING), re.M)


def test_difference_needs_an_issue_link():
    assert "Needs an issue link" in row(STEP4, "Different |")
    assert "Every difference links an issue, existing or new" in conditions()[2]


def test_missing_agents_md_is_different():
    assert "no `AGENTS.md` on `origin/main`" in row(STEP4, "Different |")


def test_closing_needs_a_repo_fetched_and_compared():
    text = conditions()[0]
    for value in (
        "At least one repo was both fetched in step 1 and compared by the scan",
        "A repo whose fetch failed does not count",
    ):
        assert value in text, f"{value!r} is not in condition 1"


def test_closing_requires_the_code_comparison():
    assert (
        "Step 3 was done for every repo in scope that is cloned, was fetched "
        "and has an `AGENTS.md` on `origin/main`"
    ) in conditions()[1]
    reasons = row(STEP4, "Not checked |").lower()
    for excuse in ("step 3", "skipped", "time"):
        assert excuse not in reasons


@pytest.mark.parametrize(
    ("title", "sentence"),
    [
        (STEP1, "`fetch failed`: the repo is not checked."),
        (STEP3, "Read every file at `origin/main`, never from the working tree"),
        (STEP3, "`origin/main not found` means the repo is not checked."),
        (STEP4, "| Exit 0, `ok` is true | No finding among the repos compared."),
        (STEP4, "Search open issues first and link an existing one."),
        (STEP4, "The month stays open meanwhile."),
        (CLOSING, "Lack of time is not a reason to skip one: the month stays open."),
    ],
)
def test_rule_sentence_is_stated(title, sentence):
    assert sentence in flat(title)


def test_closing_condition_has_its_five_parts():
    assert "closes the monthly issue when all five hold:" in flat(CLOSING)
    parts = conditions()
    assert len(parts) == 5
    for part, value in zip(
        parts,
        (
            "`fleet_checked` above 0",
            "Step 3 was done",
            "Every difference links an issue",
            "Every repo not checked is listed with its reason",
            "Every repo in scope has a row",
        ),
        strict=True,
    ):
        assert value in part


def test_not_checked_is_never_clean():
    text = row(STEP4, "Not checked |")
    for value in (
        "Not cloned",
        "fetch failed",
        "`unverified`",
        "`origin/main` not found",
        "Never written as clean",
    ):
        assert value in text, f"{value!r} is not in the Not checked row"


def test_month_stays_open_when_nothing_was_compared():
    for start in (*UNCOMPARED, "Exit 1, `ok` is true, `fleet_checked` at 0"):
        assert "Stays open" in row(STEP4, start)
    for start in UNCOMPARED:
        assert "Every repo is not checked" in row(STEP4, start)


def test_findings_row_points_to_every_condition():
    for start in ("Exit 0", "Exit 1, `ok` is true, `fleet_checked` above 0"):
        assert MAY_CLOSE in row(STEP4, start)


def test_results_row_states_step_3():
    text = flat(STEP4)
    assert "whether step 3 was done" in text
    assert "`<workspace>` row" in text
    assert "always present and judged by the scan only" in text


def test_new_issue_needs_human_direction():
    text = flat(STEP4)
    assert "`gft --directed-by" in text
    assert "asks the Studio Lead on the monthly issue" in text


def test_monthly_issue_rules():
    text = flat(STEP4).split("### The monthly issue", 1)[1]
    for value in (
        "If none is open for the month, `relay` asks the Studio Lead to direct its creation",
        "still open, it is finished first and no second one is opened",
        "names both months and says the earlier one was late",
    ):
        assert value in text, f"{value!r} is not in The monthly issue"
