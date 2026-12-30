"""WI-412: the monthly AGENTS.md review rule states its values, and its shell blocks work as written.

The blocks are taken out of the document and run in a temporary workspace, so the text and the
tested commands are the same bytes. Remotes are local repositories and `gft` is a stub.
"""

import json
import os
import re
import subprocess
from pathlib import Path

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


def test_scan_block_stops_on_stale_templates(tmp_path):
    _, clone = make_clone(
        tmp_path, "gcs-plt-gemop", {"templates/t": "1", "tools/t": "1"}
    )
    (clone / "templates" / "t").write_text("changed", encoding="utf-8")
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


def test_code_comparison_covers_stack_commands_paths():
    for check in ("Stack", "Commands", "Paths"):
        row(STEP3, f"{check} |")
