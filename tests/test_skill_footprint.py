"""Contract tests for the static footprint / load-event measurement tool (OPT-00)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools import measure_skill_footprint as m
from tools._common import ROOT, dump_json, load_json


def run(args: list[str], capsys=None) -> int:
    code = m.main(args)
    return code


def measure(profile: str, **kwargs) -> dict:
    return m.measure_profile(profile, **kwargs)


# --- profile inventory ------------------------------------------------------

def test_profile_inventory_lists_real_generated_package_files():
    result = measure("agile-v-production-delivery")
    installed = result["installed"]
    paths = [record["path"] for record in installed["files"]]
    assert "plugin.json" in paths
    assert "skills/agile-v-core/SKILL.md" in paths
    core = next(r for r in installed["files"] if r["path"] == "skills/agile-v-core/SKILL.md")
    assert core["sha256"].startswith("sha256:")
    assert core["bytes"] > 0 and core["lines"] > 0
    assert core["classification"] == "skill_body"
    assert core["metadata_bytes"] > 0 and core["body_bytes"] > 0
    assert core["metadata_bytes"] + core["body_bytes"] == core["bytes"]
    assert installed["raw_logical_package_bytes"] == installed["totals"]["bytes"]
    assert installed["compressed_zip_bytes"] > 0
    assert installed["compressed_zip_bytes"] != installed["raw_logical_package_bytes"]


def test_inventory_covers_every_installed_skill_entry_and_its_payload():
    result = measure("agile-v-production-delivery")
    installed = result["installed"]
    skill_entries = {record["skill"] for record in installed["files"] if record["skill"]}
    assert skill_entries == set(result["profile"]["include"])
    assert result["profile"]["installed_entries"] == 10
    assert all(skill in result["profile"]["include"] for skill in skill_entries)
    labels = {record["path"] for record in installed["files"]}
    assert "AGILE_V_PACKAGE_MANIFEST.json" not in labels
    assert installed["composition_errors"] == []


def test_totals_reconcile_with_per_classification_counts():
    result = measure("agile-v-production-delivery")
    installed = result["installed"]
    totals = installed["totals"]
    assert sum(r["bytes"] for r in installed["files"]) == totals["bytes"]
    assert sum(r["lines"] for r in installed["files"]) == totals["lines"]
    assert sum(totals["by_classification"].values()) == totals["bytes"]
    assert totals["by_classification"]["reference"] > 0
    assert totals["by_classification"]["skill_body"] > 0
    assert sum(r["metadata_bytes"] for r in installed["files"]) == totals["metadata_bytes"]
    assert sum(r["body_bytes"] for r in installed["files"]) == totals["body_bytes"]


def test_repository_version_and_commit_are_recorded():
    result = measure("agile-v-production-delivery")
    assert result["repository_version"] == load_json(ROOT / "package.json")["version"]
    assert len(result["commit"]) >= 7
    assert result["tool"]["version"] == m.TOOL_VERSION


# --- declared stage load sets ----------------------------------------------

def test_declared_initial_set_is_only_always_load_and_is_labelled_declared():
    result = measure("agile-v-production-delivery")
    declared = result["declared_load_set"]
    assert declared["label"] == "declared_stage_load_set_not_actual_host_loading"
    assert [s["skill"] for s in declared["selection"]["skills"]] == ["agile-v-core"]
    assert workflow_profile(result)["always_load"] == ["agile-v-core"]
    assert "declared set is not evidence of actual host loading" in declared["description"]


def test_stage_selection_resolves_always_load_plus_stage_roles():
    result = measure("agile-v-production-delivery", stage="build", domain="python")
    skills = [s["skill"] for s in result["declared_load_set"]["selection"]["skills"]]
    assert skills == ["agile-v-core", "build-agent", "test-designer", "build-agent-python"]
    roles = {s["skill"]: s["role"] for s in result["declared_load_set"]["selection"]["skills"]}
    assert roles["agile-v-core"] == "always_load"
    assert roles["build-agent"] == "stage"
    domain = next(s for s in result["declared_load_set"]["selection"]["skills"] if s["skill"] == "build-agent-python")
    assert domain["source"] == "catalog_not_in_package"
    assert domain["installed_in_profile"] is False
    warnings = result["declared_load_set"]["selection"]["warnings"]
    assert {"code": "NOT_INSTALLED_IN_PROFILE", "skill": "build-agent-python"}.items() <= \
        next(w for w in warnings if w.get("skill") == "build-agent-python").items()


def test_domain_is_rejected_outside_build_stage_and_for_unknown_domain():
    with pytest.raises(m.InputError):
        measure("agile-v-production-delivery", stage="specify", domain="python")
    with pytest.raises(m.InputError):
        measure("agile-v-production-delivery", stage="build", domain="cobol")


def test_conditional_selection_is_explicit_and_risk_floor_adds_high_assurance():
    base = measure("agile-v-production-delivery", stage="specify")
    hardened = measure("agile-v-production-delivery", stage="specify", risk="L3")
    assert all(s["skill"] not in {"threat-modeler", "agile-v-compliance", "safety-engineer"}
               for s in base["declared_load_set"]["selection"]["skills"])
    hardened_skills = {s["skill"] for s in hardened["declared_load_set"]["selection"]["skills"]}
    assert {"agile-v-compliance", "safety-engineer", "agile-v-control-matrix"} <= hardened_skills
    assert hardened["declared_load_set"]["risk_conditionals"] == ["high_assurance"]


def test_explicit_conditional_group_is_included_and_unknown_group_rejected():
    result = measure("agile-v-production-delivery", stage="specify", conditionals=["security_trigger"])
    selected = result["declared_load_set"]["selection"]["skills"]
    assert any(s["skill"] == "threat-modeler" and s["conditional_group"] == "security_trigger" for s in selected)
    with pytest.raises(m.InputError):
        measure("agile-v-production-delivery", stage="specify", conditionals=["no_such_group"])


def test_unknown_stage_risk_and_profile_are_rejected():
    with pytest.raises(m.InputError):
        measure("agile-v-production-delivery", stage="deploy")
    with pytest.raises(m.InputError):
        measure("agile-v-production-delivery", stage="specify", risk="L9")
    with pytest.raises(m.InputError):
        measure("no-such-profile")


def test_packaging_profile_without_workflow_only_reports_installed_inventory():
    result = measure("agile-v-embedded")
    declared = result["declared_load_set"]
    assert declared["selection"]["skills"] == []
    assert declared["files"] == []
    with pytest.raises(m.InputError):
        measure("agile-v-embedded", stage="build")


def workflow_profile(result: dict) -> dict:
    import yaml
    return yaml.safe_load((ROOT / "profiles" / "workflows" / "production-software.yaml").read_text())


# --- load-set events --------------------------------------------------------

def write_events(tmp_path: Path, events) -> Path:
    path = tmp_path / "events.json"
    path.write_text(json.dumps({"events": events} if not isinstance(events, list) else events), encoding="utf-8")
    return path


def test_load_set_repeat_reads_are_counted_once_for_unique_and_each_time_cumulatively(tmp_path):
    root = tmp_path / "root"
    (root / "skills" / "a" / "references").mkdir(parents=True)
    body = b"---\nname: a\n---\nhello\n" + b"x" * 100 + b"\n"
    (root / "skills" / "a" / "SKILL.md").write_bytes(body)
    (root / "skills" / "a" / "references" / "r.md").write_bytes(b"reference text\n")
    events = write_events(tmp_path, [
        {"path": "skills/a/SKILL.md"},
        {"path": "skills/a/SKILL.md"},
        {"path": "skills/a/SKILL.md", "start": 0, "end": 20},
        {"path": "skills/a/references/r.md"},
    ])
    result = m.measure_load_set(events, root=root, tokenizer_name=None)
    assert result["events_count"] == 4
    assert result["repeated_reads"] == 2
    assert result["unique_file_bytes"] == len(body) + 15
    assert result["unique_loaded_bytes"] == len(body) + 15
    assert result["cumulative_bytes"] == 2 * len(body) + 20 + 15
    classes = result["totals"]["cumulative_by_classification"]
    assert classes["reference"] == 15
    assert classes["skill_body"] > 0 and classes["metadata"] > 0
    assert sum(classes.values()) == result["cumulative_bytes"]


def test_load_set_classifies_tool_output_and_rejects_unknown_kind(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "out.log").write_text("line\n")
    events = write_events(tmp_path, [{"path": "out.log", "kind": "tool_output"}])
    result = m.measure_load_set(events, root=root, tokenizer_name=None)
    assert result["events"][0]["classification"] == "tool_output"
    assert result["totals"]["cumulative_by_classification"]["tool_output"] == 5
    bad = write_events(tmp_path, [{"path": "out.log", "kind": "secret_thought"}])
    with pytest.raises(m.InputError):
        m.measure_load_set(bad, root=root, tokenizer_name=None)


def test_load_set_partial_range_attributes_metadata_and_body(tmp_path):
    root = tmp_path / "root"
    (root / "SKILL.md").parent.mkdir(parents=True, exist_ok=True)
    data = b"---\nname: x\n---\n" + b"body " * 10
    (root / "SKILL.md").write_bytes(data)
    metadata_size = m._split_skill(data)[0]
    events = write_events(tmp_path, [
        {"path": "SKILL.md", "start": 0, "end": metadata_size},
        {"path": "SKILL.md", "start": metadata_size, "end": len(data)},
    ])
    result = m.measure_load_set(events, root=root, tokenizer_name=None)
    assert result["unique_loaded_bytes"] == len(data)
    assert result["totals"]["cumulative_metadata_bytes"] == metadata_size
    assert result["totals"]["cumulative_body_bytes"] == len(data) - metadata_size
    assert result["events"][0]["byte_range"] == [0, metadata_size]


def test_load_set_malformed_ranges_and_missing_paths_are_rejected(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "f.txt").write_bytes(b"abc")
    for bad in (
        [{"path": "f.txt", "start": 0}],
        [{"path": "f.txt", "start": 2, "end": 1}],
        [{"path": "f.txt", "start": -1, "end": 2}],
        [{"path": "f.txt", "start": 0, "end": 99}],
        [{"path": "f.txt", "start": "0", "end": 2}],
        [{"path": "absent.txt"}],
        [{"path": ""}],
        [{"path": "../outside.txt"}],
        [{"path": "f.txt", "start": True, "end": 2}],
    ):
        path = write_events(tmp_path, bad)
        with pytest.raises(m.InputError, match="."):
            m.measure_load_set(path, root=root, tokenizer_name=None)


def test_load_set_rejects_directory_symlink_and_symlink_escape(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    (root / "link.txt").symlink_to(outside)
    (root / "dir").mkdir()
    (root / "dir" / "inside.txt").write_text("ok")
    (root / "dirlink").symlink_to(tmp_path)
    for bad in ([{"path": "link.txt"}], [{"path": str(outside)}], [{"path": "dirlink/outside.txt"}],
                [{"path": "dir"}]):
        path = write_events(tmp_path, bad)
        with pytest.raises(m.InputError):
            m.measure_load_set(path, root=root, tokenizer_name=None)


# --- deterministic ordering and validation ---------------------------------

def test_output_is_deterministic_across_repeated_calls(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "b.txt").write_text("bbb")
    (root / "a.txt").write_text("aaa")
    events = write_events(tmp_path, [{"path": "b.txt"}, {"path": "a.txt"}])
    first = dump_json(m.measure_load_set(events, root=root, tokenizer_name=None))
    second = dump_json(m.measure_load_set(events, root=root, tokenizer_name=None))
    assert first == second
    loaded = m.measure_load_set(events, root=root, tokenizer_name=None)
    assert [record["path"] for record in loaded["unique_files"]] == ["a.txt", "b.txt"]
    assert [event["path"] for event in loaded["events"]] == ["b.txt", "a.txt"]
    assert m.measure_profile("agile-v-core")["installed"] == m.measure_profile("agile-v-core")["installed"]


def test_both_modes_reject_combined_profile_and_load_set(tmp_path, capsys):
    events = write_events(tmp_path, [])
    code = m.main(["--profile", "agile-v-core", "--load-set", str(events), "--json"])
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "error"


def test_cli_json_mode_and_out_file(tmp_path, capsys):
    out = tmp_path / "m.json"
    code = m.main(["--profile", "agile-v-production-delivery", "--stage", "specify", "--json", "--out", str(out)])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == json.loads(out.read_text())


# --- tokenizer handling -----------------------------------------------------

def test_unknown_tokenizer_is_rejected():
    with pytest.raises(m.InputError):
        measure("agile-v-core", tokenizer="made-up-tokenizer")


def test_unavailable_tokenizer_reports_null_with_reason():
    result = measure("agile-v-core", tokenizer="tiktoken:cl100k_base")
    tokens = result["tokens"]
    # Either the adapter is installed (counts are integers) or unavailable (null).
    assert tokens["available"] is False
    assert tokens["installed_total"] is None
    assert tokens["declared_load_set_total"] is None
    assert tokens["reason"]


def test_no_tokenizer_selected_reports_null_not_zero():
    result = measure("agile-v-core")
    assert result["tokens"]["available"] is False
    assert result["tokens"]["installed_total"] is None
    assert result["tokens"]["reason"]


# --- frozen comparison protocol (Section 6 behavioural corpus) -------------

def test_behaviour_corpus_and_protocol_are_frozen_and_valid():
    from tools import eval_skill_behavior as behavior
    manifest = behavior.load_manifest()
    assert manifest["protocol_version"] == "1.0"
    assert manifest["frozen"] is True
    cases = behavior.load_cases()
    assert len(cases) >= 24
    development = [c for c in cases if c["split"] == "development"]
    held_out = [c for c in cases if c["split"] == "held_out"]
    assert len(development) == 12 and len(held_out) >= 12
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    families = {c["family"] for c in cases}
    assert {"routing", "requirements", "build", "verification", "release_operations",
            "context_security"} <= families
    for case in cases:
        assert case["input_fixture"].strip()
        assert case["expected"]
        assert isinstance(case["expected"].get("critical_rules", []), list)
        assert case["labels"] in {"rubric", "independent"}
    # held-out cases are locked by a digest that changes if any is edited
    assert behavior.held_out_digest() == manifest["held_out_digest"]
    assert behavior.cases_digest() == manifest["cases_digest"]


def test_behaviour_scorer_rejects_invalid_and_counts_missing_as_not_passed():
    from tools import eval_skill_behavior as behavior
    cases = behavior.load_cases()
    assert behavior.validate_result(behavior.example_record()) == []
    bad = behavior.example_record()
    bad.pop("case_id")
    assert behavior.validate_result(bad)
    always_pass = [behavior.passing_record(case) for case in cases]
    summary = behavior.score_runs(cases, always_pass)
    assert summary["executed"] == len(cases)
    partial = always_pass[:2]
    summary = behavior.score_runs(cases, partial)
    assert summary["executed"] == 2 and summary["missing"] == len(cases) - 2
    assert summary["status_counts"]["not_executed"] == len(cases) - 2
    assert summary["coverage"] < 1.0
