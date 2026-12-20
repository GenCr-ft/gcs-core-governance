#!/usr/bin/env python3
"""
verify_tool_pins.py — each preflight tool has exactly one exact pin.

Checks tooling/ssot/.tool-versions-gft for the six host binaries the `preflight` hook
calls (gcs-plt-gemop#1307): gitleaks, gdformat, markdownlint, detect-secrets, shellcheck
and pre-commit. WI-408, modelled on scripts/verify_node_pin.py.

Candidate lines are chosen with the consumer's own selector (gcd-onboarding-scripts
get_ssot_tool_version reads a line starting with the tool name and one space), so a line
the consumer would read is never skipped here, then judged strictly on raw bytes: no
stripping, no newline translation, ASCII digits only.
"""

import re

TOOLS = (
    "gitleaks",
    "gdformat",
    "markdownlint",
    "detect-secrets",
    "shellcheck",
    "pre-commit",
)

_N = rb"(0|[1-9][0-9]*)"  # canonical: no leading zeros, so "exact" is byte-exact
_VERSION_RE = re.compile(_N + rb"\." + _N + rb"\." + _N)


def _text(line: bytes) -> str:
    return repr(line.decode("utf-8", "backslashreplace"))


def check(tool_versions: bytes) -> list[tuple[str, str]]:
    """Return (rule, message) for every violation; empty when every tool is pinned once."""
    out: list[tuple[str, str]] = []
    lines = tool_versions.split(b"\n")
    for tool in TOOLS:
        prefix = tool.encode() + b" "
        pins = [ln for ln in lines if ln.startswith(prefix)]
        if not pins:
            out.append(("PIN_MISSING", f"{tool}: no pin line `{tool} X.Y.Z` found"))
            continue
        if len(pins) > 1:
            out.append(
                (
                    "PIN_DUPLICATE",
                    f"{tool}: exactly one pin expected, found {len(pins)}",
                )
            )
        for ln in pins:
            if _VERSION_RE.fullmatch(ln[len(prefix) :]) is None:
                out.append(
                    (
                        "PIN_FORMAT",
                        f"{tool}: pin line {_text(ln)} is not `{tool} X.Y.Z` (exact, ASCII digits)",
                    )
                )
    return out
