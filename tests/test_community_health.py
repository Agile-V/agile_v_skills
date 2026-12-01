"""Repository discovery and contribution surfaces remain complete and current."""
from __future__ import annotations

from pathlib import Path
import json
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_community_health_files_exist() -> None:
    required = {
        "CODE_OF_CONDUCT.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "CITATION.cff",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/ISSUE_TEMPLATE/skill_proposal.yml",
    }
    missing = {path for path in required if not (ROOT / path).is_file()}
    assert not missing


def test_community_yaml_is_valid() -> None:
    paths = [ROOT / "CITATION.cff", *sorted((ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml"))]
    for path in paths:
        assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict), path


def test_public_docs_link_to_growth_resources() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    docs = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    for link in ("docs/tutorials/README.md", "docs/COMPARISONS.md", "docs/SHOWCASE.md"):
        assert link in readme
    for link in ("OUTREACH_KIT.md", "GROWTH_METRICS.md"):
        assert link in docs


def test_root_documentation_stays_focused() -> None:
    root_markdown = {path.name for path in ROOT.glob("*.md")}
    assert not root_markdown & {
        "V1.5_RELEASE_NOTES.md",
        "V1.6_RELEASE_NOTES.md",
        "V2.0_RELEASE_NOTES.md",
        "CONTRIBUTIONS.md",
    }
    assert len((ROOT / "README.md").read_text(encoding="utf-8").splitlines()) <= 350


def test_external_use_register_is_bounded() -> None:
    path = ROOT / "docs/EXTERNAL_USE_REGISTER.md"
    text = path.read_text(encoding="utf-8").casefold()
    assert "b48825e86810fd64eebe100023fd35cc194e1468" in text
    assert "not an endorsement" in text
    assert "not a certification" in text
    assert "external use register" in (ROOT / "docs/README.md").read_text(encoding="utf-8").casefold()


def test_ssdf_mapping_is_primary_source_and_not_a_conformity_claim() -> None:
    text = (ROOT / "docs/standards/NIST_SSDF_MAPPING.md").read_text(encoding="utf-8")
    assert "https://csrc.nist.gov/pubs/sp/800/218/final" in text
    assert "https://csrc.nist.gov/pubs/sp/800/218/a/final" in text
    assert "Not a certification" in text or "not a certification" in text
    assert "SP 800-218A" in text


def test_readme_proof_counts_match_catalog_and_schemas():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    catalog = json.loads((ROOT / "catalog/skills.json").read_text())
    assert int(re.search(r"\*\*(\d+) skills\*\*", text)[1]) == len(catalog["skills"])
    assert int(re.search(r"\*\*(\d+) evidence schemas\*\*", text)[1]) == len(list((ROOT / "schemas").glob("*.schema.json")))
    assert "python -m pytest tests -q" in text
    assert not re.search(r"\*\*\d+ contract tests\*\*|\*\*v\d+\.\d+\.x\*\*", text)


def test_docs_do_not_hard_code_a_release_line():
    paths = [
        "README.md", "AGENTS.md", "SKILL_ROUTING_GUIDE.md", "PERFORMANCE.md", "SECURITY.md",
        "docs/README.md", "docs/INSTALL_PROFILES.md", "docs/GOLDEN_JOURNEY.md", "docs/OUTREACH_KIT.md",
    ]
    for path in paths:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert not re.search(r"\bv?\d+\.\d+\.x\b", text), f"{path} hard-codes a release line; refer to package.json"


def test_agents_and_readme_name_every_draft_skill():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    catalog = json.loads((ROOT / "catalog/skills.json").read_text())
    drafts = {entry["name"] for entry in catalog["skills"] if entry["status"] == "draft"}
    grouped = {"venture-strategist", "rd-innovator", "gtm-executor", "business-operations"} | {
        name for name in drafts if name.startswith("chief-")
    }
    for name in sorted(drafts):
        assert f"`{name}`" in readme, f"README preview list lacks {name}"
        if name not in grouped:
            assert f"`{name}`" in agents, f"AGENTS.md draft list lacks {name}"
        assert re.search(rf"{re.escape(name)}/\s+# \[Draft\]", agents), f"AGENTS.md tree does not mark {name} [Draft]"
