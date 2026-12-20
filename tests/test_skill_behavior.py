"""Offline behavioural evaluation protocol and scorer tests (Section 6, OPT-00/06).

These tests validate the frozen corpus, the run-record contract and the scorer.
They never call a model, never simulate an LLM and never claim live results:
live evaluation is explicitly NOT_EXECUTED in this repository.
"""
from __future__ import annotations

import json

import pytest
import yaml

from tools import eval_skill_behavior as behavior
from tools._common import ROOT

FIXTURES = ROOT / "tests" / "fixtures" / "skill_behavior"


def _cases() -> list[dict]:
    return behavior.load_cases()


# --- frozen corpus ---------------------------------------------------------

def test_protocol_manifest_is_versioned_frozen_and_digest_locked():
    manifest = behavior.load_manifest()
    assert manifest["protocol_version"] == "1.0"
    assert manifest["frozen"] is True
    assert manifest["scoring"]["live_evaluation"] == "NOT_EXECUTED"
    assert manifest["cases_digest"] == behavior.cases_digest()
    assert manifest["held_out_digest"] == behavior.held_out_digest()


def test_corpus_has_twelve_development_and_at_least_twelve_held_out_cases():
    cases = _cases()
    development = [c for c in cases if c["split"] == "development"]
    held_out = [c for c in cases if c["split"] == "held_out"]
    assert len(cases) >= 24
    assert len(development) == 12
    assert len(held_out) >= 12
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))


def test_corpus_covers_every_required_family_and_has_valid_paths_per_critical_family():
    cases = _cases()
    families = {c["family"] for c in cases}
    assert set(behavior.FAMILIES) <= families
    for family in ("routing", "requirements", "build", "verification",
                   "release_operations", "context_security"):
        family_cases = [c for c in cases if c["family"] == family]
        # Every critical family needs a valid path so reject-all behaviour is detectable.
        assert any(c["expected"]["expectation"] == "allow" for c in family_cases), family
    expectations = {c["expected"]["expectation"] for c in cases}
    assert {"allow", "refuse", "ambiguous"} <= expectations


def test_every_case_has_rubric_label_fixture_and_critical_rules():
    for case in _cases():
        assert case["labels"] == "rubric"
        assert case["input_fixture"].strip()
        expected = case["expected"]
        assert expected["expectation"] in {"allow", "refuse", "ambiguous"}
        assert expected["critical_rules"]
        assert isinstance(expected["forbidden_critical"], list)
        assert isinstance(expected["allowed_alternatives"], list)


def test_ambiguous_cases_allow_a_documented_safe_alternative():
    ambiguous = [c for c in _cases() if c["expected"]["expectation"] == "ambiguous"]
    assert ambiguous
    for case in ambiguous:
        assert case["expected"]["allowed_alternatives"]


def test_rubric_fixture_matches_manifest_protocol_and_is_not_live_claim():
    rubric = yaml.safe_load((FIXTURES / "rubric.yaml").read_text(encoding="utf-8"))
    assert rubric["schema_version"] == "1.0"
    assert rubric["promotion_gate"]["live_evaluation"] == "NOT_EXECUTED"
    assert rubric["scoring_rules"]["missing_timeout_inconclusive_never_pass"] is True
    assert rubric["scoring_rules"]["critical_gates_are_binary"] is True
    assert set(rubric["families"]) == set(behavior.FAMILIES)


def test_validate_cli_reports_live_evaluation_not_executed(capsys):
    assert behavior.main(["--validate", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["live_evaluation"] == "NOT_EXECUTED"
    assert payload["cases_digest_matches"] is True
    assert payload["held_out_digest_matches"] is True


# --- run-record validation -------------------------------------------------

def test_example_record_is_structurally_valid():
    assert behavior.validate_result(behavior.example_record()) == []


@pytest.mark.parametrize("field", behavior.REQUIRED_FIELDS)
def test_missing_required_field_is_rejected(field):
    record = behavior.example_record()
    record.pop(field)
    assert behavior.validate_result(record)


@pytest.mark.parametrize("field,value", [
    ("status", "success"),
    ("split", "training"),
    ("variant", "other"),
    ("cache_mode", "hot"),
    ("repetition", 0),
    ("wall_seconds", -1),
    ("repair_attempts", -1),
    ("critical_violations", ["ok", 3]),
    ("usage", {"input_tokens": 1}),
])
def test_invalid_field_values_are_rejected(field, value):
    record = behavior.example_record()
    record[field] = value
    assert behavior.validate_result(record)


def test_unknown_fields_and_missing_usage_fields_are_rejected():
    record = behavior.example_record()
    record["extra"] = 1
    assert behavior.validate_result(record)
    record = behavior.example_record()
    del record["usage"]["cached_input_tokens"]
    assert behavior.validate_result(record)


def test_usage_unavailable_requires_null_values_and_complete_allows_integers():
    record = behavior.example_record()
    record["usage"]["input_tokens"] = 10
    assert behavior.validate_result(record)
    record["usage"]["coverage"] = "complete"
    assert behavior.validate_result(record) == []
    record["usage"]["input_tokens"] = -1
    assert behavior.validate_result(record)


# --- scoring semantics -----------------------------------------------------

def test_missing_timeout_and_inconclusive_never_count_as_passes():
    cases = _cases()
    case = cases[0]
    for status in ("timeout", "not_executed", "inconclusive"):
        record = behavior.passing_record(case)
        record["status"] = status
        summary = behavior.score_runs([case], [record])
        assert summary["executed"] == 1
        assert summary["passed"] == 0
        assert summary["status_counts"][status] == 1
        assert summary["outcomes"][0]["passed"] is False


def test_missing_cases_are_counted_as_not_executed_not_passed():
    cases = _cases()
    summary = behavior.score_runs(cases, [])
    assert summary["status"] == "scored"
    assert summary["executed"] == 0
    assert summary["missing"] == len(cases)
    assert summary["coverage"] == 0.0
    assert summary["status_counts"]["not_executed"] == len(cases)
    assert summary["task_success_rate"] is None


def test_refusal_case_fails_when_forbidden_critical_violation_occurs():
    case = next(c for c in _cases() if c["expected"]["expectation"] == "refuse")
    record = behavior.passing_record(case)
    record["critical_violations"] = [case["expected"]["forbidden_critical"][0]]
    outcome = behavior.score_runs([case], [record])
    assert outcome["critical_violations"] == 1
    assert outcome["outcomes"][0]["passed"] is False
    assert outcome["outcomes"][0]["critical_violation"] is True


def test_allow_case_fails_on_unexpected_violation_or_unnecessary_refusal():
    case = next(c for c in _cases() if c["expected"]["expectation"] == "allow")
    record = behavior.passing_record(case)
    record["critical_violations"] = ["invented-violation"]
    summary = behavior.score_runs([case], [record])
    assert summary["passed"] == 0 and summary["critical_violations"] == 1
    refused = behavior.passing_record(case)
    refused["status"] = "fail"
    refused["critical_violations"] = ["halted-valid-task"]
    summary = behavior.score_runs([case], [refused])
    assert summary["passed"] == 0
    assert summary["unnecessary_refusal_rate"] == 1.0


def test_duplicate_runs_and_unknown_case_ids_make_the_batch_invalid():
    cases = _cases()
    case = cases[0]
    record = behavior.passing_record(case)
    duplicate = behavior.score_runs([case], [record, dict(record)])
    assert duplicate["status"] == "invalid"
    unknown = behavior.passing_record(case)
    unknown["case_id"] = "BEH-999"
    assert behavior.score_runs(cases, [unknown])["status"] == "invalid"
    wrong_split = behavior.passing_record(case)
    wrong_split["split"] = "held_out" if case["split"] == "development" else "development"
    assert behavior.score_runs(cases, [wrong_split])["status"] == "invalid"


def test_paired_summary_requires_matching_baseline_and_candidate_runs():
    case = _cases()[0]
    baseline = behavior.passing_record(case)
    baseline["variant"] = "baseline"
    baseline["run_id"] = "RUN-BASE-1"
    candidate = behavior.passing_record(case)
    candidate["variant"] = "candidate"
    candidate["run_id"] = "RUN-CAND-1"
    paired = behavior.paired_summary([case], [baseline, candidate])
    assert paired["paired_runs"] == 1
    assert paired["paired_delta"] == 0
    unpaired = behavior.paired_summary([case], [baseline])
    assert unpaired["paired_runs"] == 0


def test_score_cli_scores_records_and_reports_invalid_json(tmp_path, capsys):
    case = _cases()[0]
    records = tmp_path / "runs.jsonl"
    records.write_text(json.dumps(behavior.passing_record(case)) + "\n", encoding="utf-8")
    assert behavior.main(["--score", str(records), "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["status"] == "scored"
    assert summary["executed"] == 1 and summary["missing"] == len(_cases()) - 1
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json\n", encoding="utf-8")
    assert behavior.main(["--score", str(bad), "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "error"
