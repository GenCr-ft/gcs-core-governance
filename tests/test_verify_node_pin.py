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
