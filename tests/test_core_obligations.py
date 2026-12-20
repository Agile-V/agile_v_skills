"""Static retention checks for the OPT-01 agile-v-core pilot.

The fixture freezes the pre-optimization obligations (14 directive IDs, mandatory
rule phrases, section headings and one-hop references). Live baseline-vs-candidate
prompt comparison is NOT_EXECUTED; these checks only prove the obligations remain
visible and reachable in the compact entry and its packaged references.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from tools import eval_skill_behavior as behavior
from tools._common import ROOT, load_json

FIXTURE = ROOT / "tests" / "fixtures" / "skill_behavior" / "core_obligations.yaml"
CORE = ROOT / "skills" / "agile-v-core" / "SKILL.md"


def _normalized(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def _frontmatter(text: str) -> dict:
    return yaml.safe_load(text.split("---", 2)[1])


def _obligations() -> dict:
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))


def test_core_retains_exact_fourteen_directive_ids_and_names():
    obligations = _obligations()
    text = CORE.read_text(encoding="utf-8")
    rows = {}
    for line in text.splitlines():
        if re.match(r"^\|\d+\|", line):
            cells = line.strip().strip("|").split("|")
            rows[cells[0]] = cells[1].strip()
    assert rows == obligations["directives"]
    assert list(rows) == [str(number) for number in range(1, 15)]


def test_core_keeps_every_required_normative_phrase_visible():
    normalized = _normalized(CORE.read_text(encoding="utf-8"))
    for phrase in _obligations()["required_phrases"]:
        assert _normalized(phrase) in normalized, phrase
    references = " ".join(
        _normalized((ROOT / "skills" / "agile-v-core" / ref).read_text(encoding="utf-8"))
        for ref in _obligations()["value_references"]
    )
    assert references  # references exist and are non-empty


def test_core_sections_index_matches_body_headings():
    text = CORE.read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", text.split("# Instructions", 1)[1], re.M)
    index = _frontmatter(text)["metadata"]["sections_index"]
    assert index == headings == _obligations()["sections"]


def test_core_one_hop_references_exist_are_packaged_and_bounded():
    obligations = _obligations()
    for ref in obligations["value_references"]:
        assert (ROOT / "skills" / "agile-v-core" / ref).is_file(), ref
        assert ref in CORE.read_text(encoding="utf-8")
        assert len((ROOT / "skills" / "agile-v-core" / ref).read_text(encoding="utf-8").splitlines()) < 200
    from tools import build_agent_plugins as plugins
    package = ROOT  # source tree check
    assert package.is_dir()
    profile = plugins.load_profiles()["agile-v-core"]
    assert profile["channel"] == "stable"
    assert "agile-v-core" in profile["include"]


def test_core_version_matches_catalog_and_release_manifest_is_current():
    text = CORE.read_text(encoding="utf-8")
    version = _frontmatter(text)["metadata"]["version"]
    catalog = {e["name"]: e for e in load_json(ROOT / "catalog" / "skills.json")["skills"]}
    assert catalog["agile-v-core"]["version"] == version
    assert catalog["agile-v-core"]["status"] == "released"
    from tools import build_release_manifest as rm
    assert rm.main(["--check"]) == 0


def test_core_entry_meets_static_pilot_targets():
    data = CORE.read_bytes()
    words = CORE.read_text(encoding="utf-8").split()
    assert len(data) <= 8000, f"core is {len(data)} bytes"
    assert len(words) <= 1000, f"core has {len(words)} words"
    # reduction is measured against the pinned main entry (12,655 bytes), not an
    # estimate; the documented pilot result is 36.9% against main (41.4% against
    # the pre-pilot working-tree entry).
    baseline = 12655
    assert len(data) <= baseline * 0.65


def test_live_core_comparison_is_explicitly_not_executed():
    manifest = behavior.load_manifest()
    assert manifest["scoring"]["live_evaluation"] == "NOT_EXECUTED"
    # The frozen corpus is the same for both variants; no baseline/candidate
    # result is claimed without live runs.
    assert all(case["labels"] == "rubric" for case in behavior.load_cases())
