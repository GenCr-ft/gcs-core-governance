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

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOL_VERSIONS = REPO_ROOT / "tooling" / "ssot" / ".tool-versions-gft"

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


def _defect(version: bytes) -> str:
    """The rule for a version that is not X.Y.Z, one per defect (AC-4 of #408).

    Order matters: trailing whitespace and non-ASCII bytes hide other defects, so they are
    named first; a leading zero is named only when the rest of the shape is X.Y.Z.
    """
    if version.endswith((b" ", b"\t", b"\r")):
        return "PIN_TRAILING_SPACE"
    if any(b > 127 for b in version):
        return "PIN_NON_ASCII"
    if re.fullmatch(rb"[0-9]+\.[0-9]+\.[0-9]+", version) and re.search(
        rb"(^|\.)0[0-9]", version
    ):
        return "PIN_LEADING_ZERO"
    return "PIN_FORMAT"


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
            version = ln[len(prefix) :]
            if _VERSION_RE.fullmatch(version) is None:
                out.append(
                    (
                        _defect(version),
                        f"{tool}: pin line {_text(ln)} is not `{tool} X.Y.Z` (exact, ASCII digits)",
                    )
                )
    return out


# --- self-test: every rule must be able to fire on its own ------------------------

_GOOD = b"".join(t.encode() + b" 1.2.3\n" for t in TOOLS)
_CASES = [
    ("missing pin", _GOOD.replace(b"gitleaks 1.2.3\n", b""), "PIN_MISSING"),
    ("duplicate pin", _GOOD + b"gitleaks 1.2.4\n", "PIN_DUPLICATE"),
    ("tab separator", _GOOD.replace(b"gitleaks 1", b"gitleaks\t1"), "PIN_MISSING"),
    (
        "leading zero",
        _GOOD.replace(b"gitleaks 1.2.3", b"gitleaks 01.2.3"),
        "PIN_LEADING_ZERO",
    ),
    (
        "trailing space",
        _GOOD.replace(b"gitleaks 1.2.3", b"gitleaks 1.2.3 "),
        "PIN_TRAILING_SPACE",
    ),
    (
        "CRLF",
        _GOOD.replace(b"gitleaks 1.2.3\n", b"gitleaks 1.2.3\r\n"),
        "PIN_TRAILING_SPACE",
    ),
    ("no patch", _GOOD.replace(b"gitleaks 1.2.3", b"gitleaks 1.2"), "PIN_FORMAT"),
    (
        "Arabic-Indic digit",
        _GOOD.replace(b"gitleaks 1.2.3", "gitleaks \u0661.2.3".encode()),
        "PIN_NON_ASCII",
    ),
]


def self_test() -> int:
    bad = 0
    total = 0

    def report(ok: bool, label: str) -> None:
        nonlocal bad, total
        total += 1
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {label}")

    got = check(_GOOD)
    report(got == [], f"good file -> no violations {got if got else ''}".rstrip())
    got = check(_GOOD + b"gitleaks-extra 9\n  gitleaks 9\n")
    report(
        got == [],
        f"longer name and indented line are not candidates {got if got else ''}".rstrip(),
    )
    for label, data, rule in _CASES:
        rules = {r for r, _ in check(data)}
        report(rule in rules, f"{label} -> {rule}")
    print(f"DONE {total}")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--tool-versions", type=Path, default=TOOL_VERSIONS)
    parser.add_argument(
        "--self-test", action="store_true", help="prove every rule can fire"
    )
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        data = args.tool_versions.read_bytes()
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    violations = check(data)
    for rule, message in violations:
        print(f"FAIL {rule}: {message}")
    if violations:
        return 1
    print(
        f"PASS: all {len(TOOLS)} preflight tools are pinned once ({args.tool_versions.name})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
