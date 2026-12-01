"""Stable Agent Plugin packages ship only skills, not this repository's tools/ or templates/.

Every skill installed by a stable package must therefore stay usable when a referenced
checker or template is absent (DECISIONS D7):

- a skill that tells the agent to run ``tools/check_*.py`` also carries the standard
  fallback sentence (record the check as ``NOT_AVAILABLE``, never a pass, and perform
  the listed checks manually);
- a skill that points at ``templates/AI_RUN_MANIFEST.yaml`` or ``.agile-v/aibom/``
  (draft ``agile-v-aibom``) does not make it unconditionally mandatory: it also names the
  evidence-summary fallback.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "packaging" / "agent-plugins" / "profiles.yaml"
CATALOG = ROOT / "catalog" / "skills.json"

CHECKER_RE = re.compile(r"tools/check_[a-z0-9_]+\.py")
CHECKER_FALLBACK = "record the check as `NOT_AVAILABLE` (never a pass)"
AI_MANIFEST_RE = re.compile(r"templates/AI_RUN_MANIFEST\.yaml|\.agile-v/aibom/")
AI_MANIFEST_FALLBACK = "in the evidence summary instead"
# Accept the D7 wording or an equivalent sentence that names the evidence-summary stand-in.
AI_MANIFEST_FALLBACK_RE = re.compile(r"not available[^.]{0,200}evidence summary|evidence summary instead")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _stable_skills() -> list[str]:
    profiles = {entry["name"]: entry for entry in yaml.safe_load(PROFILES.read_text(encoding="utf-8"))["profiles"]}

    def include(name: str) -> list[str]:
        entry = profiles[name]
        inherited = include(entry["extends"]) if entry.get("extends") else []
        return inherited + list(entry.get("include", []))

    names: set[str] = set()
    for name, entry in profiles.items():
        if entry.get("channel") == "stable":
            names.update(include(name))
    return sorted(names)


def _skill_path(name: str) -> Path:
    by_name = {entry["name"]: entry for entry in json.loads(CATALOG.read_text(encoding="utf-8"))["skills"]}
    path = ROOT / by_name[name]["path"]
    return path / "SKILL.md" if path.is_dir() else path


def checker_fallback_missing(text: str) -> bool:
    return bool(CHECKER_RE.search(text)) and CHECKER_FALLBACK not in _flat(text)


def ai_manifest_unconditional(text: str) -> bool:
    return bool(AI_MANIFEST_RE.search(text)) and not AI_MANIFEST_FALLBACK_RE.search(_flat(text))


STABLE_SKILLS = _stable_skills()


def test_stable_packages_are_not_empty():
    assert len(STABLE_SKILLS) > 10
    assert "agile-v-core" in STABLE_SKILLS


def test_guard_detects_missing_fallbacks():
    assert checker_fallback_missing("Run `python tools/check_trace.py --json`.")
    assert not checker_fallback_missing(
        "Run `python tools/check_trace.py --json`. If the Agile V checker is not available in this "
        "workspace, record the check as\n`NOT_AVAILABLE` (never a pass) and perform the listed checks manually."
    )
    assert ai_manifest_unconditional("Create it from `templates/AI_RUN_MANIFEST.yaml`.")
    assert ai_manifest_unconditional("Material AI influence requires `.agile-v/aibom/<task_id>/AI_RUN_MANIFEST.yaml`.")
    assert not ai_manifest_unconditional(
        "Create it from `templates/AI_RUN_MANIFEST.yaml`; when it is not available, record the run context "
        "in the evidence summary instead."
    )
    assert ai_manifest_unconditional(
        "Create it from `templates/AI_RUN_MANIFEST.yaml`. It is not available offline. Attach the evidence summary."
    )


@pytest.mark.parametrize("skill", STABLE_SKILLS)
def test_checker_instructions_have_not_available_fallback(skill: str):
    text = _skill_path(skill).read_text(encoding="utf-8")
    assert not checker_fallback_missing(text), (
        f"{skill} references {sorted(set(CHECKER_RE.findall(text)))} but lacks the D7 fallback sentence "
        f"('{CHECKER_FALLBACK} and perform the listed checks manually'); stable packages do not ship tools/"
    )


@pytest.mark.parametrize("skill", STABLE_SKILLS)
def test_ai_run_manifest_is_not_unconditionally_mandatory(skill: str):
    text = _skill_path(skill).read_text(encoding="utf-8")
    assert not ai_manifest_unconditional(text), (
        f"{skill} points at the draft AI run manifest template without the evidence-summary fallback "
        f"('{AI_MANIFEST_FALLBACK}'); stable packages do not ship templates/ and agile-v-aibom is preview"
    )
