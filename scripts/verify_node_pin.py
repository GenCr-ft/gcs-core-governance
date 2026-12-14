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

import re

SUPPORTED_MAJOR = 26

PIN_RE = re.compile(rb"nodejs ([0-9]+)\.([0-9]+)\.([0-9]+)")
IMAGE_RE = re.compile(rb"docker\.io/library/node:([0-9]+)\.([0-9]+)\.([0-9]+)-slim")
SKIPPED_BY_CONSUMER_RE = re.compile(rb"\s*(#|$)")


def _lines(data: bytes) -> list[bytes]:
    return data.split(b"\n")


def _repository(line: bytes) -> bytes:
    """The line without an `@digest` and without a trailing `:tag`."""
    if b"@" in line:
        return line.split(b"@", 1)[0]
    colon, slash = line.rfind(b":"), line.rfind(b"/")
    return line[:colon] if colon > slash else line


def _is_node_image(line: bytes) -> bool:
    if SKIPPED_BY_CONSUMER_RE.match(line):
        return False
    return _repository(line).strip().rsplit(b"/", 1)[-1] == b"node"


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

    if len(pin_ok) == 1 and len(pins) == 1 and len(image_ok) == 1 and len(images) == 1:
        if pin_ok[0] != image_ok[0]:
            fmt = lambda v: ".".join(map(str, v))  # noqa: E731
            out.append(
                (
                    "VERSION_MISMATCH",
                    f"node image version {fmt(image_ok[0])} differs from the nodejs pin {fmt(pin_ok[0])}",
                )
            )
    return out
