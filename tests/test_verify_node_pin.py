"""WI-403: the Node pin files agree and stay on a supported major (design #404 v3, [IMPL] #405).

The script is loaded with spec_from_file_location (there is no scripts/__init__.py), lazily,
so a missing script fails each test with its own message instead of one collection error.
"""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "verify_node_pin.py"

GOOD_TOOL = (
    b"# header\n"
    b"# nodejs 20.18.0 (a comment is never a candidate)\n"
    b"nodejs 26.13.0\n"
    b"python 3.11.5\n"
    b"opentofu 1.6.0\n"
    b"poetry 2.4.1\n"
)
GOOD_DOCKER = (
    b"# header\n"
    b"\n"
    b"docker.io/library/node:26.13.0-slim\n"
    b"docker.io/library/python:3.11-slim\n"
    b"docker.io/library/postgres:16-alpine\n"
    b"docker.io/library/redis:7-alpine\n"
)
NODE_LINE = b"docker.io/library/node:26.13.0-slim\n"
PIN_LINE = b"nodejs 26.13.0\n"


class _Lazy:
    """Loads the script on first attribute access, so a failure is the test's own."""

    _mod = None

    def __getattr__(self, name):
        if _Lazy._mod is None:
            spec = importlib.util.spec_from_file_location("verify_node_pin", SCRIPT)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _Lazy._mod = mod
        return getattr(_Lazy._mod, name)


@pytest.fixture
def vnp():
    return _Lazy()


def tool(**kw):
    """GOOD_TOOL with PIN_LINE replaced."""
    return GOOD_TOOL.replace(PIN_LINE, kw["pin"])


def docker(line):
    """GOOD_DOCKER with the node line replaced (b'' removes it)."""
    return GOOD_DOCKER.replace(NODE_LINE, line)


# (case id, tool bytes, docker bytes, rule that must fire, message fragment)
MUST_FIRE = [
    (
        "missing pin",
        GOOD_TOOL.replace(PIN_LINE, b""),
        GOOD_DOCKER,
        "PIN_COUNT",
        "exactly one nodejs pin",
    ),
    (
        "duplicate pin",
        GOOD_TOOL + b"nodejs 26.13.0\n",
        GOOD_DOCKER,
        "PIN_COUNT",
        "exactly one nodejs pin",
    ),
    (
        "pin CRLF",
        tool(pin=b"nodejs 26.13.0\r\n"),
        GOOD_DOCKER,
        "PIN_FORMAT",
        "not X.Y.Z",
    ),
    (
        "pin trailing space",
        tool(pin=b"nodejs 26.13.0 \n"),
        GOOD_DOCKER,
        "PIN_FORMAT",
        "not X.Y.Z",
    ),
    (
        "pin Arabic-Indic digits",
        tool(pin="nodejs ٢٦.13.0\n".encode()),
        GOOD_DOCKER,
        "PIN_FORMAT",
        "not X.Y.Z",
    ),
    (
        "pin without patch",
        tool(pin=b"nodejs 26.13\n"),
        GOOD_DOCKER,
        "PIN_FORMAT",
        "not X.Y.Z",
    ),
    (
        "pin on Node 20",
        tool(pin=b"nodejs 20.18.0\n"),
        docker(b"docker.io/library/node:20.18.0-slim\n"),
        "PIN_MAJOR",
        "major",
    ),
    (
        "pin on Node 22",
        tool(pin=b"nodejs 22.1.0\n"),
        docker(b"docker.io/library/node:22.1.0-slim\n"),
        "PIN_MAJOR",
        "major",
    ),
    (
        "missing node image",
        GOOD_TOOL,
        docker(b""),
        "IMAGE_COUNT",
        "exactly one node image",
    ),
    (
        "two node images",
        GOOD_TOOL,
        GOOD_DOCKER + b"docker.io/library/node:20-slim\n",
        "IMAGE_COUNT",
        "exactly one node image",
    ),
    (
        "digest line",
        GOOD_TOOL,
        docker(b"docker.io/library/node@sha256:" + b"a" * 64 + b"\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "registry with port",
        GOOD_TOOL,
        docker(b"localhost:5000/library/node:26.13.0-slim\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "tag and digest as a second node image",
        GOOD_TOOL,
        GOOD_DOCKER + b"docker.io/library/node:20-slim@sha256:" + b"a" * 64 + b"\n",
        "IMAGE_COUNT",
        "exactly one node image",
    ),
    (
        "tag and digest as the only node image",
        GOOD_TOOL,
        docker(b"docker.io/library/node:26.13.0-slim@sha256:" + b"a" * 64 + b"\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "pin with a leading zero",
        tool(pin=b"nodejs 026.13.0\n"),
        GOOD_DOCKER,
        "PIN_FORMAT",
        "not X.Y.Z",
    ),
    (
        "leading-whitespace node image",
        GOOD_TOOL,
        GOOD_DOCKER + b"  docker.io/library/node:20-slim\n",
        "IMAGE_COUNT",
        "exactly one node image",
    ),
    (
        "tagless line",
        GOOD_TOOL,
        docker(b"docker.io/library/node\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "image CRLF",
        GOOD_TOOL,
        docker(b"docker.io/library/node:26.13.0-slim\r\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "image trailing space",
        GOOD_TOOL,
        docker(b"docker.io/library/node:26.13.0-slim \n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "floating image tag",
        GOOD_TOOL,
        docker(b"docker.io/library/node:26-slim\n"),
        "IMAGE_FORMAT",
        "not docker.io/library/node:X.Y.Z-slim",
    ),
    (
        "image patch differs from the pin",
        GOOD_TOOL,
        docker(b"docker.io/library/node:26.13.1-slim\n"),
        "VERSION_MISMATCH",
        "differs from the nodejs pin",
    ),
]


def test_good_files_have_no_violations(vnp):
    assert vnp.check(GOOD_TOOL, GOOD_DOCKER) == []


def test_a_mynode_image_is_not_a_candidate(vnp):
    extra = GOOD_DOCKER + b"docker.io/library/mynode:20-slim\n"
    assert vnp.check(GOOD_TOOL, extra) == []


@pytest.mark.parametrize(
    "tool_bytes,docker_bytes,rule,fragment",
    [c[1:] for c in MUST_FIRE],
    ids=[c[0] for c in MUST_FIRE],
)
def test_each_case_fires_its_own_rule(vnp, tool_bytes, docker_bytes, rule, fragment):
    # Membership, never the exact set: a pin and an image can co-fire VERSION_MISMATCH.
    got = vnp.check(tool_bytes, docker_bytes)
    messages = [msg for r, msg in got if r == rule]
    assert messages, f"{rule} did not fire; got {got}"
    assert any(fragment in m for m in messages), messages


def run_cli(*args, cwd=ROOT):
    import subprocess
    import sys

    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        check=False,
    )


def write_pair(tmp_path, tool_bytes, docker_bytes):
    tv, di = tmp_path / "tv", tmp_path / "di"
    tv.write_bytes(tool_bytes)
    di.write_bytes(docker_bytes)
    return ["--tool-versions", str(tv), "--docker-images", str(di)]


def test_cli_exits_0_on_agreeing_files(tmp_path):
    result = run_cli(*write_pair(tmp_path, GOOD_TOOL, GOOD_DOCKER))
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("PASS")


def test_cli_exits_1_and_names_the_rule_on_a_bad_pin(tmp_path):
    bad = tool(pin=b"nodejs 20.18.0\n")
    result = run_cli(
        *write_pair(tmp_path, bad, docker(b"docker.io/library/node:20.18.0-slim\n"))
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "FAIL PIN_MAJOR:" in result.stdout


def test_cli_exits_2_on_an_unreadable_file(tmp_path):
    args = write_pair(tmp_path, GOOD_TOOL, GOOD_DOCKER)
    args[1] = str(tmp_path / "absent")
    result = run_cli(*args)
    assert result.returncode == 2, result.stdout + result.stderr


def test_cli_exits_2_on_a_usage_error():
    assert run_cli("--no-such-flag").returncode == 2


def test_cli_defaults_do_not_depend_on_the_cwd(tmp_path):
    # The repo files pass, from any cwd, with identical output.
    here, there = run_cli(cwd=ROOT), run_cli(cwd=tmp_path)
    assert (here.returncode, here.stdout) == (there.returncode, there.stdout)
    assert here.returncode == 0


def test_self_test_runs_every_case_and_prints_done():
    result = run_cli("--self-test")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    passes = [ln for ln in lines if ln.startswith("PASS ")]
    assert not [ln for ln in lines if ln.startswith("FAIL ")]
    assert lines[-1] == f"DONE {len(passes)}"
    assert len(passes) >= len(MUST_FIRE) + 2
    for rule in (
        "PIN_COUNT",
        "PIN_FORMAT",
        "PIN_MAJOR",
        "IMAGE_COUNT",
        "IMAGE_FORMAT",
        "VERSION_MISMATCH",
    ):
        assert any(rule in ln for ln in passes), rule


def test_the_repo_pin_files_pass_the_verifier():
    result = run_cli()
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_pin_file_headers_name_the_supported_node_and_the_enforcement(vnp):
    tool_text = (ROOT / "tooling/ssot/.tool-versions-gft").read_text(encoding="utf-8")
    docker_text = (ROOT / "tooling/ssot/.docker-images-gft").read_text(encoding="utf-8")
    for label, text in (("tool-versions", tool_text), ("docker-images", docker_text)):
        header = "\n".join(ln for ln in text.splitlines() if ln.startswith("#"))
        assert f"Node {vnp.SUPPORTED_MAJOR}" in header, label
        assert "verify_node_pin.py" in header, label


def test_test_sh_runs_the_verifier_and_its_self_test():
    lines = [
        ln.strip() for ln in (ROOT / "test.sh").read_text(encoding="utf-8").splitlines()
    ]
    assert "python3 scripts/verify_node_pin.py" in lines
    assert "python3 scripts/verify_node_pin.py --self-test" in lines
