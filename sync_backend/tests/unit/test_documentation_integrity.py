from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[3]
DOC_FILES = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "docs" / "TECHNICAL_DOCUMENTATION.md",
    REPO_ROOT / "docs" / "USER_DOCUMENTATION.md",
    REPO_ROOT / "docs" / "ARCHITECTURE_DECISIONS.md",
    REPO_ROOT / "docs" / "TECHNICAL_DEFENSE.md",
    REPO_ROOT / "docs" / "ACCEPTANCE_EVIDENCE.md",
    REPO_ROOT / "docs" / "technical" / "reliability-and-recovery.md",
    REPO_ROOT / "docs" / "technical" / "performance-and-quality-gates.md",
]
README_HEADINGS = [
    "Overview",
    "Delivered Capabilities",
    "Architecture Summary",
    "Technology Stack",
    "Prerequisites",
    "Quick Start",
    "Service Topology",
    "Test Data",
    "Running Synchronization",
    "Running Tests and Quality Checks",
    "Configuration",
    "Documentation Index",
    "Known Limitations",
    "License or Repository Inheritance Note",
]
FORBIDDEN_TOKENS = [
    "TODO",
    "TBD",
    "FIXME",
    "<backend-production-package>",
    "<replace-me>",
    "your-password",
    "example.com",
]
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")


def test_required_final_documentation_files_exist() -> None:
    missing = [path.relative_to(REPO_ROOT).as_posix() for path in DOC_FILES if not path.is_file()]

    assert missing == []


def test_readme_has_required_headings_in_order() -> None:
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    positions = []
    for heading in README_HEADINGS:
        marker = f"## {heading}"
        assert marker in text
        positions.append(text.index(marker))

    assert positions == sorted(positions)


def test_documentation_has_no_unresolved_placeholders_or_unsupported_cli_modes() -> None:
    failures: list[str] = []
    for path in DOC_FILES:
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN_TOKENS:
            if token in text:
                failures.append(f"{path.relative_to(REPO_ROOT).as_posix()}: {token}")
        if "--mode" in text:
            failures.append(f"{path.relative_to(REPO_ROOT).as_posix()}: unsupported --mode syntax")

    assert failures == []


def test_documentation_relative_links_resolve() -> None:
    failures: list[str] = []
    for path in DOC_FILES:
        text = path.read_text(encoding="utf-8")
        for raw_target in MARKDOWN_LINK_RE.findall(text):
            target = raw_target.split("#", 1)[0]
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            if not (path.parent / target).resolve().exists():
                failures.append(f"{path.relative_to(REPO_ROOT).as_posix()} -> {raw_target}")

    assert failures == []


def test_env_example_keys_are_documented() -> None:
    env_keys = []
    for line in (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            env_keys.append(stripped.split("=", 1)[0])
    user_doc = (REPO_ROOT / "docs" / "USER_DOCUMENTATION.md").read_text(encoding="utf-8")

    missing = [key for key in env_keys if f"`{key}`" not in user_doc]

    assert missing == []


def test_documented_compose_services_exist() -> None:
    compose_text = (REPO_ROOT / "compose.yaml").read_text(encoding="utf-8")
    services = set(re.findall(r"^  ([a-z0-9-]+):$", compose_text, flags=re.MULTILINE))
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    expected_services = {
        "odoo-db",
        "odoo-init",
        "odoo",
        "odoo-seed",
        "sync-db",
        "sync-migrate",
        "sync",
        "sync-backend-test",
    }

    assert expected_services <= services
    assert all(f"`{service}`" in readme for service in expected_services)
