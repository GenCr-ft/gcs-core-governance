#!/usr/bin/env python3
"""
verify_node_pin.py — the Node pin files agree and stay on a supported major.

Checks tooling/ssot/.tool-versions-gft (the `nodejs` pin) against
tooling/ssot/.docker-images-gft (the Node image), the two files that
gcd-onboarding-scripts reads. WI-403, design GenCr-ft/gcs-core-governance#404 v3.

Candidate lines are chosen with the consumer's own selectors, so a line the consumer
would read is never skipped here, then judged strictly on raw bytes: no stripping, no
newline translation, ASCII digits only.

  pins:   every line starting `nodejs ` (the consumer greps `^nodejs `).
  images: every line the consumer pulls (`grep -vE '^\\s*(#|$)'`) whose repository path,
          after removing an `@digest` and a trailing `:tag`, has `node` as its last
          path segment.
"""

import argparse
import re
import sys
from pathlib import Path

SUPPORTED_MAJOR = 26
REPO_ROOT = Path(__file__).resolve().parent.parent
TOOL_VERSIONS = REPO_ROOT / "tooling" / "ssot" / ".tool-versions-gft"
DOCKER_IMAGES = REPO_ROOT / "tooling" / "ssot" / ".docker-images-gft"

_N = rb"(0|[1-9][0-9]*)"  # canonical: no leading zeros, so "exact" is byte-exact
PIN_RE = re.compile(rb"nodejs " + _N + rb"\." + _N + rb"\." + _N)
IMAGE_RE = re.compile(
    rb"docker\.io/library/node:" + _N + rb"\." + _N + rb"\." + _N + rb"-slim"
)
SKIPPED_BY_CONSUMER_RE = re.compile(rb"\s*(#|$)")


def _lines(data: bytes) -> list[bytes]:
    return data.split(b"\n")


def _repository(line: bytes) -> bytes:
    """The line without an `@digest` and then without a trailing `:tag`."""
    line = line.split(b"@", 1)[0]
    colon, slash = line.rfind(b":"), line.rfind(b"/")
    return line[:colon] if colon > slash else line


def _is_node_image(line: bytes) -> bool:
    if SKIPPED_BY_CONSUMER_RE.match(line):
        return False
    return _repository(line).strip().rsplit(b"/", 1)[-1] == b"node"


def _dotted(version: tuple[int, ...]) -> str:
    return ".".join(map(str, version))


def _text(line: bytes) -> str:
    return repr(line.decode("utf-8", "backslashreplace"))


def check(tool_versions: bytes, docker_images: bytes) -> list[tuple[str, str]]:
    """Return (rule, message) for every violation; empty when the files agree."""
    out: list[tuple[str, str]] = []

    pins = [ln for ln in _lines(tool_versions) if ln.startswith(b"nodejs ")]
    if len(pins) != 1:
        out.append(("PIN_COUNT", f"exactly one nodejs pin expected, found {len(pins)}"))
    pin_ok = []
    for ln in pins:
        m = PIN_RE.fullmatch(ln)
        if m is None:
            out.append(
                (
                    "PIN_FORMAT",
                    f"pin line {_text(ln)} is not X.Y.Z (nodejs MAJOR.MINOR.PATCH)",
                )
            )
        else:
            pin_ok.append(tuple(int(g) for g in m.groups()))
    if len(pins) == 1 and pin_ok and pin_ok[0][0] != SUPPORTED_MAJOR:
        out.append(
            (
                "PIN_MAJOR",
                f"nodejs pin major {pin_ok[0][0]} is not the supported major {SUPPORTED_MAJOR}",
            )
        )

    images = [ln for ln in _lines(docker_images) if _is_node_image(ln)]
    if len(images) != 1:
        out.append(
            (
                "IMAGE_COUNT",
                f"exactly one node image line expected, found {len(images)}",
            )
        )
    image_ok = []
    for ln in images:
        m = IMAGE_RE.fullmatch(ln)
        if m is None:
            out.append(
                (
                    "IMAGE_FORMAT",
                    f"image line {_text(ln)} is not docker.io/library/node:X.Y.Z-slim",
                )
            )
        else:
            image_ok.append(tuple(int(g) for g in m.groups()))

    if len(pins) == len(pin_ok) == 1 and len(images) == len(image_ok) == 1:
        if pin_ok[0] != image_ok[0]:
            out.append(
                (
                    "VERSION_MISMATCH",
                    f"node image version {_dotted(image_ok[0])} differs from the nodejs pin {_dotted(pin_ok[0])}",
                )
            )
    return out


# --- self-test: every rule must be able to fire on its own ------------------------

_PIN = b"nodejs 26.13.0\n"
_NODE = b"docker.io/library/node:26.13.0-slim\n"
_TOOL = b"# nodejs 20.18.0 (a comment)\n" + _PIN + b"python 3.11.5\n"
_DOCKER = b"# images\n\n" + _NODE + b"docker.io/library/redis:7-alpine\n"


def _t(pin: bytes) -> bytes:
    return _TOOL.replace(_PIN, pin)


def _d(node: bytes) -> bytes:
    return _DOCKER.replace(_NODE, node)


_SLIM = b"docker.io/library/node:%s-slim\n"
_CASES = [
    ("missing pin", _TOOL.replace(_PIN, b""), _DOCKER, "PIN_COUNT"),
    ("duplicate pin", _TOOL + _PIN, _DOCKER, "PIN_COUNT"),
    ("pin CRLF", _t(b"nodejs 26.13.0\r\n"), _DOCKER, "PIN_FORMAT"),
    ("pin trailing space", _t(b"nodejs 26.13.0 \n"), _DOCKER, "PIN_FORMAT"),
    (
        "pin Arabic-Indic digits",
        _t("nodejs \u0662\u0666.13.0\n".encode()),
        _DOCKER,
        "PIN_FORMAT",
    ),
    ("pin without patch", _t(b"nodejs 26.13\n"), _DOCKER, "PIN_FORMAT"),
    ("pin on Node 20", _t(b"nodejs 20.18.0\n"), _d(_SLIM % b"20.18.0"), "PIN_MAJOR"),
    ("pin on Node 22", _t(b"nodejs 22.1.0\n"), _d(_SLIM % b"22.1.0"), "PIN_MAJOR"),
    ("missing node image", _TOOL, _d(b""), "IMAGE_COUNT"),
    ("two node images", _TOOL, _DOCKER + _SLIM % b"20", "IMAGE_COUNT"),
    (
        "digest line",
        _TOOL,
        _d(b"docker.io/library/node@sha256:" + b"a" * 64 + b"\n"),
        "IMAGE_FORMAT",
    ),
    (
        "registry with port",
        _TOOL,
        _d(b"localhost:5000/library/node:26.13.0-slim\n"),
        "IMAGE_FORMAT",
    ),
    (
        "tag and digest as a second node image",
        _TOOL,
        _DOCKER + b"docker.io/library/node:20-slim@sha256:" + b"a" * 64 + b"\n",
        "IMAGE_COUNT",
    ),
    (
        "tag and digest as the only node image",
        _TOOL,
        _d(b"docker.io/library/node:26.13.0-slim@sha256:" + b"a" * 64 + b"\n"),
        "IMAGE_FORMAT",
    ),
    ("pin with a leading zero", _t(b"nodejs 026.13.0\n"), _DOCKER, "PIN_FORMAT"),
    (
        "leading-whitespace node image",
        _TOOL,
        _DOCKER + b"  docker.io/library/node:20-slim\n",
        "IMAGE_COUNT",
    ),
    ("tagless line", _TOOL, _d(b"docker.io/library/node\n"), "IMAGE_FORMAT"),
    (
        "image CRLF",
        _TOOL,
        _d(b"docker.io/library/node:26.13.0-slim\r\n"),
        "IMAGE_FORMAT",
    ),
    (
        "image trailing space",
        _TOOL,
        _d(b"docker.io/library/node:26.13.0-slim \n"),
        "IMAGE_FORMAT",
    ),
    ("floating image tag", _TOOL, _d(_SLIM % b"26"), "IMAGE_FORMAT"),
    ("image patch differs", _TOOL, _d(_SLIM % b"26.13.1"), "VERSION_MISMATCH"),
]


def self_test() -> int:
    bad = 0
    total = 0

    def report(ok: bool, label: str) -> None:
        nonlocal bad, total
        total += 1
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {label}")

    got = check(_TOOL, _DOCKER)
    report(got == [], f"good files -> no violations {got if got else ''}".rstrip())
    got = check(_TOOL, _DOCKER + b"docker.io/library/mynode:20-slim\n")
    report(
        got == [],
        f"mynode image is not a candidate -> no violations {got if got else ''}".rstrip(),
    )
    for label, tool_bytes, docker_bytes, rule in _CASES:
        rules = {r for r, _ in check(tool_bytes, docker_bytes)}
        report(rule in rules, f"{label} -> {rule}")
    print(f"DONE {total}")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--tool-versions", type=Path, default=TOOL_VERSIONS)
    parser.add_argument("--docker-images", type=Path, default=DOCKER_IMAGES)
    parser.add_argument(
        "--self-test", action="store_true", help="prove every rule can fire"
    )
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        tool_bytes = args.tool_versions.read_bytes()
        docker_bytes = args.docker_images.read_bytes()
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    violations = check(tool_bytes, docker_bytes)
    for rule, message in violations:
        print(f"FAIL {rule}: {message}")
    if violations:
        return 1
    print(
        f"PASS: nodejs pin and node image agree on Node {SUPPORTED_MAJOR} ({args.tool_versions.name})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
