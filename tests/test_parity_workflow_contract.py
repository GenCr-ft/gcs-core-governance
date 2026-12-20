"""WI-325: the parity workflow meets its static contract (design #386 v6)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "tests" / "check_parity_workflow_contract.py"


def run_checker(*args):
    return subprocess.run(
        [sys.executable, str(CHECKER), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )


def test_parity_workflow_meets_contract():
    result = run_checker()
    assert result.returncode != 2, (
        result.stdout + result.stderr
    )  # never a checker crash
    assert result.stdout.splitlines()[-1] == "RESULT: PASS"


def load_checker():
    import importlib.util

    spec = importlib.util.spec_from_file_location("checker", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_self_test_baseline_paths_equal_the_real_workflow():
    checker = load_checker()
    import yaml

    wf = yaml.safe_load((ROOT / checker.WORKFLOW_REL).read_text(encoding="utf-8"))
    on = checker.triggers(wf)
    for trig in ("pull_request", "push"):
        assert set(on[trig]["paths"]) == set(checker.BASELINE_PATHS), trig


def test_non_mapping_with_is_reported_not_a_crash():
    checker = load_checker()
    wf = checker.baseline()
    checker._step(wf, "S8")["with"] = ["not", "a", "mapping"]
    rep = checker.check(wf, checker.SYNTHETIC_TRACKED)
    assert "C0" in rep.fails


def test_paths_globs_follow_github_semantics():
    checker = load_checker()
    assert checker.covered("config-engines/a/b.yml", ["config-engines/**"])
    assert not checker.covered("scripts/sub/x.py", ["scripts/*.py"])
    assert checker.covered("scripts/x.py", ["scripts/*.py"])


def test_secret_hidden_behind_a_brace_fails_c8():
    checker = load_checker()
    wf = checker.baseline()
    wf["name"] = "${{ format('{0}', secrets.CROSS_REPO_PAT) }}"
    assert set(checker.check(wf, checker.SYNTHETIC_TRACKED).fails) == {"C8"}


def test_checker_self_test_proves_every_check_can_fail():
    result = run_checker("--self-test")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == "SELF-TEST: PASS"


NODE_PIN_PATHS = (
    "tooling/ssot/.tool-versions-gft",
    "tooling/ssot/.docker-images-gft",
    "scripts/verify_node_pin.py",
)


def test_node_pin_steps_are_in_the_contract():
    checker = load_checker()
    by_id = {s["id"]: s for s in checker.STEPS}
    assert by_id["S12"]["run"] == (
        "python3 scripts/verify_node_pin.py "
        "--tool-versions tooling/ssot/.tool-versions-gft "
        "--docker-images tooling/ssot/.docker-images-gft"
    )
    assert by_id["S13"]["run"] == "python3 scripts/verify_node_pin.py --self-test"
    assert [s["id"] for s in checker.STEPS][-4:] == ["S12", "S13", "S14", "S15"]


def test_node_pin_paths_are_baseline_and_tracked():
    checker = load_checker()
    for path in NODE_PIN_PATHS:
        assert path in checker.BASELINE_PATHS, path
        assert path in checker.SYNTHETIC_TRACKED, path


def test_node_pin_mutations_exist_and_expect_the_right_check():
    checker = load_checker()
    expected = {
        "S12 removed": {"C0"},
        "S13 removed": {"C0"},
        "node pin file removed from both paths": {"C3"},
        "docker images file removed from both paths": {"C3"},
        "node pin verifier removed from both paths": {"C3"},
    }
    got = {label: fail for label, _, fail, _ in checker.MUTATIONS}
    for label, fail in expected.items():
        assert got.get(label) == fail, label


TOOL_PIN_PATH = "scripts/verify_tool_pins.py"


def test_tool_pin_steps_are_in_the_contract():
    checker = load_checker()
    by_id = {s["id"]: s for s in checker.STEPS}
    assert by_id["S14"]["name"] == "Verify the preflight tool pins"
    assert by_id["S14"]["run"] == (
        "python3 scripts/verify_tool_pins.py "
        "--tool-versions tooling/ssot/.tool-versions-gft"
    )
    assert by_id["S15"]["name"] == "Self-test the tool pin verifier"
    assert by_id["S15"]["run"] == "python3 scripts/verify_tool_pins.py --self-test"


def test_tool_pin_verifier_is_baseline_and_tracked():
    checker = load_checker()
    assert TOOL_PIN_PATH in checker.BASELINE_PATHS
    assert TOOL_PIN_PATH in checker.SYNTHETIC_TRACKED


def test_tool_pin_mutations_exist_and_expect_the_right_check():
    checker = load_checker()
    expected = {
        "S14 removed": {"C0"},
        "S15 removed": {"C0"},
        "tool pin verifier removed from both paths": {"C3"},
    }
    got = {label: fail for label, _, fail, _ in checker.MUTATIONS}
    for label, fail in expected.items():
        assert got.get(label) == fail, label


def test_the_real_workflow_runs_the_tool_pin_steps_and_watches_the_script():
    wf = (ROOT / ".github" / "workflows" / "agent-context-parity.yml").read_text()
    assert wf.count("scripts/verify_tool_pins.py") == 4, wf.count(
        "scripts/verify_tool_pins.py"
    )
    assert "name: Verify the preflight tool pins" in wf
    assert "name: Self-test the tool pin verifier" in wf
