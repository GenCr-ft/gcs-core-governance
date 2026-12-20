"""WI-408: the six preflight tools are pinned, exactly once each, in .tool-versions-gft.

The script is loaded with spec_from_file_location (there is no scripts/__init__.py), lazily,
so a missing script fails each test with its own message instead of one collection error.
Candidate lines are the consumer's own: a line starting with the tool name and one space.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "verify_tool_pins.py"

TOOLS = (
    "gitleaks",
    "gdformat",
    "markdownlint",
    "detect-secrets",
    "shellcheck",
    "pre-commit",
)

GOOD = (
    b"# header\n"
    b"# gitleaks 1.0.0 (a comment is never a candidate)\n"
    b"nodejs 26.13.0\n"
    b"python 3.11.5\n"
    b"gitleaks 8.18.4\n"
    b"detect-secrets 1.5.0\n"
    b"shellcheck 0.10.0\n"
    b"markdownlint 0.45.0\n"
    b"gdformat 4.5.0\n"
    b"pre-commit 4.6.0\n"
)


class _Lazy:
    """Loads the script on first attribute access, so a failure is the test's own."""

    _mod = None

    def __getattr__(self, name):
        if _Lazy._mod is None:
            spec = importlib.util.spec_from_file_location("verify_tool_pins", SCRIPT)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _Lazy._mod = mod
        return getattr(_Lazy._mod, name)


@pytest.fixture
def vtp():
    return _Lazy()


def replace(old: bytes, new: bytes) -> bytes:
    assert GOOD.count(old) == 1, old
    return GOOD.replace(old, new)


def test_good_file_has_no_violations(vtp):
    assert vtp.check(GOOD) == []


def test_the_six_tools_are_the_ones_the_hook_calls(vtp):
    assert tuple(vtp.TOOLS) == TOOLS


@pytest.mark.parametrize("tool", TOOLS)
def test_a_missing_pin_names_the_tool(vtp, tool):
    data = b"".join(
        ln + b"\n"
        for ln in GOOD.split(b"\n")
        if not ln.startswith(tool.encode() + b" ")
    )
    got = vtp.check(data)
    assert [r for r, _ in got] == ["PIN_MISSING"], got
    assert tool in got[0][1]


@pytest.mark.parametrize("tool", TOOLS)
def test_a_duplicate_pin_names_the_tool(vtp, tool):
    got = vtp.check(GOOD + tool.encode() + b" 9.9.9\n")
    assert "PIN_DUPLICATE" in [r for r, _ in got], got
    assert any(tool in m for r, m in got if r == "PIN_DUPLICATE")


# (case id, the pin line replacing `gitleaks 8.18.4`, the rule that must fire).
# AC-4 asks for a distinct rule per defect: leading zero, non-ASCII digit and trailing
# space each have their own; the remaining shapes are PIN_FORMAT.
MALFORMED = [
    ("leading zero", b"gitleaks 08.18.4\n", "PIN_LEADING_ZERO"),
    ("middle leading zero", b"gitleaks 8.018.4\n", "PIN_LEADING_ZERO"),
    ("trailing space", b"gitleaks 8.18.4 \n", "PIN_TRAILING_SPACE"),
    ("trailing tab", b"gitleaks 8.18.4\t\n", "PIN_TRAILING_SPACE"),
    ("CRLF", b"gitleaks 8.18.4\r\n", "PIN_TRAILING_SPACE"),
    ("Arabic-Indic digit", "gitleaks \u0668.18.4\n".encode(), "PIN_NON_ASCII"),
    ("fullwidth digit", "gitleaks 8.18.\uff14\n".encode(), "PIN_NON_ASCII"),
    ("two spaces", b"gitleaks  8.18.4\n", "PIN_FORMAT"),
    ("no patch", b"gitleaks 8.18\n", "PIN_FORMAT"),
    ("four components", b"gitleaks 8.18.4.1\n", "PIN_FORMAT"),
    ("v prefix", b"gitleaks v8.18.4\n", "PIN_FORMAT"),
    ("range", b"gitleaks >=8.18.4\n", "PIN_FORMAT"),
    ("empty version", b"gitleaks \n", "PIN_FORMAT"),
]


@pytest.mark.parametrize("label,line,rule", MALFORMED, ids=[m[0] for m in MALFORMED])
def test_a_malformed_pin_fails_with_its_own_rule_and_the_tool_name(
    vtp, label, line, rule
):
    got = vtp.check(replace(b"gitleaks 8.18.4\n", line))
    assert [r for r, _ in got] == [rule], got
    assert "gitleaks" in got[0][1]


def test_the_three_defects_of_ac_4_have_three_distinct_rules(vtp):
    rules = {
        label: vtp.check(replace(b"gitleaks 8.18.4\n", line))[0][0]
        for label, line, _ in MALFORMED
        if label in ("leading zero", "trailing space", "Arabic-Indic digit")
    }
    assert len(set(rules.values())) == 3, rules
    assert "PIN_FORMAT" not in rules.values(), rules


def test_a_tab_separator_is_not_the_consumers_line_so_the_pin_is_missing(vtp):
    got = vtp.check(replace(b"gitleaks 8.18.4\n", b"gitleaks\t8.18.4\n"))
    assert [r for r, _ in got] == ["PIN_MISSING"], got


def test_a_longer_name_is_not_a_candidate_for_a_shorter_tool(vtp):
    got = vtp.check(GOOD + b"gitleaks-extra 1.0.0\npre-commit-hooks 5.0.0\n")
    assert got == []


def test_leading_whitespace_is_not_a_candidate(vtp):
    got = vtp.check(GOOD + b"  gitleaks 9.9.9\n")
    assert got == []


def test_every_tool_defect_is_reported_not_only_the_first(vtp):
    data = replace(b"gitleaks 8.18.4\n", b"gitleaks 08.18.4\n").replace(
        b"shellcheck 0.10.0\n", b""
    )
    rules = sorted(r for r, _ in vtp.check(data))
    assert rules == ["PIN_LEADING_ZERO", "PIN_MISSING"]


# --- the real file (AC-1, AC-2) -----------------------------------------------------

REAL = ROOT / "tooling" / "ssot" / ".tool-versions-gft"
# The revisions the studio pre-commit configs already use (approaches comment on #408);
# pre-commit is the version installed on the Studio Lead's host.
PINS = {
    "gitleaks": "8.18.4",
    "detect-secrets": "1.5.0",
    "shellcheck": "0.10.0",
    "markdownlint": "0.45.0",
    "gdformat": "4.5.0",
    "pre-commit": "4.6.0",
}


def _pins_in(data: bytes) -> dict:
    out = {}
    for ln in data.decode().split("\n"):
        name, _, version = ln.partition(" ")
        if name in PINS:
            out[name] = version
    return out


def test_the_real_file_passes_the_verifier(vtp):
    assert vtp.check(REAL.read_bytes()) == []


def test_the_real_file_holds_the_chosen_versions():
    assert _pins_in(REAL.read_bytes()) == PINS


def test_the_header_names_the_installer_and_the_verifier_for_each_tool():
    header = [ln for ln in REAL.read_text().split("\n") if ln.startswith("#")]
    for tool in TOOLS:
        rows = [ln for ln in header if ln.startswith("#   " + tool + " ")]
        assert len(rows) == 1, (tool, rows)
        assert "gcd-onboarding-scripts" in rows[0], rows[0]
        assert "gft doctor" in rows[0], rows[0]


def test_the_node_pin_check_still_passes_on_the_real_files():
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_node_pin.py")],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert done.returncode == 0, done.stdout + done.stderr


# --- the command line (AC-3) --------------------------------------------------------


def _run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


def test_cli_passes_on_the_real_file():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.startswith("PASS"), done.stdout


def test_cli_fails_with_the_rule_and_the_tool_name(tmp_path):
    bad = tmp_path / "tool-versions"
    bad.write_bytes(GOOD.replace(b"shellcheck 0.10.0\n", b""))
    done = _run("--tool-versions", str(bad))
    assert done.returncode == 1, done.stdout + done.stderr
    assert "FAIL PIN_MISSING: shellcheck" in done.stdout, done.stdout


def test_cli_exits_2_when_the_file_cannot_be_read(tmp_path):
    done = _run("--tool-versions", str(tmp_path / "absent"))
    assert done.returncode == 2, done.stdout + done.stderr
    assert done.stderr.startswith("ERROR"), done.stderr


def test_self_test_proves_every_rule_can_fire():
    done = _run("--self-test")
    assert done.returncode == 0, done.stdout + done.stderr
    for rule in (
        "PIN_MISSING",
        "PIN_DUPLICATE",
        "PIN_FORMAT",
        "PIN_LEADING_ZERO",
        "PIN_NON_ASCII",
        "PIN_TRAILING_SPACE",
    ):
        assert f"-> {rule}" in done.stdout, (rule, done.stdout)
    assert "FAIL" not in done.stdout, done.stdout
    assert done.stdout.rstrip().splitlines()[-1].startswith("DONE "), done.stdout


def test_test_sh_runs_the_verifier_and_its_self_test():
    lines = (ROOT / "test.sh").read_text().splitlines()
    assert "python3 scripts/verify_tool_pins.py" in lines
    assert "python3 scripts/verify_tool_pins.py --self-test" in lines
