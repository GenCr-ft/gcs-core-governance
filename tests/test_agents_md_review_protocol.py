"""WI-412: the monthly AGENTS.md review rule states its values, and its shell blocks work as written.

The blocks are taken out of the document and run in a temporary workspace, so the text and the
tested commands are the same bytes. Remotes are local repositories and `gft` is a stub.
"""

import re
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
