"""Generated absorbed reference modules for the standard production pack (C1)."""
from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from tools import build_skill_references as refs
from tools._common import load_json

ROOT = Path(__file__).resolve().parents[1]


def _catalog() -> dict[str, dict]:
    return {entry["name"]: entry for entry in load_json(ROOT / "catalog" / "skills.json")["skills"]}


def test_references_are_current_with_generator():
    assert refs.main(["--check"]) == 0


def test_standard_pack_has_at_most_ten_discoverable_entries():
    profiles = {entry["name"]: entry for entry in yaml.safe_load(
        (ROOT / "packaging" / "agent-plugins" / "profiles.yaml").read_text())["profiles"]}
    assert len(profiles["agile-v-production-delivery"]["include"]) <= 10


def test_every_retained_entry_is_stable_and_carries_its_reference_map():
    catalog = _catalog()
    for target, references in refs.REFERENCE_MAP.items():
        assert catalog[target]["status"] == "released"
        for reference in references:
            path = ROOT / "skills" / target / reference
            assert path.is_file(), reference
            text = path.read_text(encoding="utf-8")
            assert text.startswith("<!-- Generated from "), reference
            assert "tools/build_skill_references.py" in text
            assert "Do not edit this copy" in text


def test_reference_header_digest_matches_canonical_source():
    catalog = _catalog()
    for target, references in refs.REFERENCE_MAP.items():
        for reference, source in references.items():
            source_path = ROOT / Path(catalog[source]["path"])
            expected = "sha256:" + hashlib.sha256(source_path.read_bytes()).hexdigest()
            text = (ROOT / "skills" / target / reference).read_text(encoding="utf-8")
            header = text.splitlines()[0]
            assert f"version {catalog[source]['version']}, status {catalog[source]['status']}" in header
            assert expected in header, (target, reference)


def test_catalog_aliases_point_at_existing_reference_modules():
    catalog = load_json(ROOT / "catalog" / "skills.json")
    skills = {entry["name"]: entry for entry in catalog["skills"]}
    aliases = catalog.get("aliases", {})
    assert aliases
    for old, target in aliases.items():
        assert old in skills
        assert target["retained"] in skills
        assert (ROOT / target["reference"]).is_file(), target["reference"]
        assert target["status"] in {"legacy-shim", "deprecated"}
        assert target["reference"].startswith("skills/" + target["retained"] + "/references/")


def test_absorbed_reference_modules_keep_checker_fallback_sentences():
    """Generated copies stay self-contained for installed packages lacking tools/."""
    fallback = "record the check as `NOT_AVAILABLE` (never a pass)"
    for path in ROOT.glob("skills/*/references/**/*.md"):
        text = " ".join(path.read_text(encoding="utf-8").split())
        if "tools/check_" in text:
            assert fallback in text, path


def test_package_build_excludes_skill_internal_tests_and_examples(tmp_path):
    from tools import build_agent_plugins as b
    profile = {"name": "excl", "channel": "stable", "description": "synthetic package profile",
               "include": ["system-understanding-agent", "agile-v-core"]}
    package = b.build_package(profile, tmp_path, skills=b.catalog_skills(), version="0.0.0",
                              commit="x", tree_clean=True)
    skill = package / "skills" / "system-understanding-agent"
    assert (skill / "SKILL.md").is_file()
    assert not (skill / "tests").exists()
    assert not (skill / "examples").exists()
    manifest = load_json(package / "AGILE_V_PACKAGE_MANIFEST.json")
    record = next(r for r in manifest["skills"] if r["skill"] == "system-understanding-agent")
    assert "tests/activation_cases.md" in record["excluded_paths"]
    assert "examples/input_change_request.md" in record["excluded_paths"]


def test_generated_references_are_packaged_with_retained_entries(tmp_path):
    from tools import build_agent_plugins as b
    profile = {"name": "refs", "channel": "stable", "description": "synthetic package profile",
               "include": ["agile-v-core", "requirement-architect", "logic-gatekeeper"]}
    package = b.build_package(profile, tmp_path, skills=b.catalog_skills(), version="0.0.0",
                              commit="x", tree_clean=True)
    assert (package / "skills" / "requirement-architect" / "references" / "discovery.md").is_file()
    assert (package / "skills" / "requirement-architect" / "references" / "ux-spec.md").is_file()
