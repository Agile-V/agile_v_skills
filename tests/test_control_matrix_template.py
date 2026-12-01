"""Tests for the Agile-V control matrix template and schema."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "templates" / "agile-v" / "CONTROL_MATRIX.example.yaml"
SCHEMA = ROOT / "schemas" / "CONTROL_MATRIX.schema.json"


def _load_example() -> dict:
    return yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))


def _load_schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# File existence
# ---------------------------------------------------------------------------


def test_example_file_exists():
    assert EXAMPLE.exists(), f"Template not found: {EXAMPLE}"


def test_schema_file_exists():
    assert SCHEMA.exists(), f"Schema not found: {SCHEMA}"


# ---------------------------------------------------------------------------
# Parse checks
# ---------------------------------------------------------------------------


def test_example_parses_as_yaml():
    data = _load_example()
    assert isinstance(data, dict)


def test_schema_parses_as_json():
    schema = _load_schema()
    assert isinstance(schema, dict)


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------


def test_example_validates_against_schema():
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        pytest.skip("jsonschema not installed")
    schema = _load_schema()
    data = _load_example()
    validator = Draft202012Validator(schema)
    errors = list(validator.iter_errors(data))
    assert not errors, f"Schema validation errors: {[str(e) for e in errors]}"


# ---------------------------------------------------------------------------
# Required top-level sections
# ---------------------------------------------------------------------------


def test_required_top_level_keys():
    data = _load_example()
    for key in ("version", "default_fail_mode", "controls"):
        assert key in data, f"Missing top-level key: {key}"


def test_controls_is_non_empty_list():
    data = _load_example()
    assert isinstance(data["controls"], list)
    assert len(data["controls"]) > 0


# ---------------------------------------------------------------------------
# Per-control checks
# ---------------------------------------------------------------------------


REQUIRED_CONTROL_KEYS = [
    "id",
    "status",
    "scope",
    "applies_to",
    "minimum_risk_level",
    "data_class",
    "tools",
    "model",
    "logs",
    "max_permissions",
    "human_gates",
    "tests",
    "cost_limit",
    "rollback",
    "owner",
    "review",
]

REQUIRED_OWNER_KEYS = [
    "business_owner",
    "technical_owner",
    "security_owner",
    "reviewer",
]


def test_controls_have_required_keys():
    data = _load_example()
    for control in data["controls"]:
        cid = control.get("id", "<unknown>")
        for key in REQUIRED_CONTROL_KEYS:
            assert key in control, f"Control {cid} missing key: {key}"


def test_controls_have_owner_fields():
    data = _load_example()
    for control in data["controls"]:
        cid = control.get("id", "<unknown>")
        owner = control.get("owner", {})
        for key in REQUIRED_OWNER_KEYS:
            assert key in owner, f"Control {cid} missing owner field: {key}"


def test_draft_controls_may_have_tbd_owners():
    """Draft controls may contain TBD placeholders; active controls must not."""
    data = _load_example()
    for control in data["controls"]:
        if control.get("status") == "active":
            cid = control.get("id", "<unknown>")
            owner = control.get("owner", {})
            for key in REQUIRED_OWNER_KEYS:
                val = owner.get(key, "")
                assert val not in ("TBD", "", None), (
                    f"Active control {cid} has unresolved owner: {key}={val!r}"
                )


# ---------------------------------------------------------------------------
# Tool overlap check
# ---------------------------------------------------------------------------


def test_no_allowed_forbidden_overlap():
    data = _load_example()
    for control in data["controls"]:
        cid = control.get("id", "<unknown>")
        tools = control.get("tools", {})
        allowed = set(tools.get("allowed", []))
        forbidden = set(tools.get("forbidden", []))
        overlap = allowed & forbidden
        assert not overlap, (
            f"Control {cid} has tools in both allowed and forbidden: {sorted(overlap)}"
        )


# ---------------------------------------------------------------------------
# Human gate shape
# ---------------------------------------------------------------------------


def test_human_gates_required_before_shape():
    data = _load_example()
    for control in data["controls"]:
        cid = control.get("id", "<unknown>")
        gates = control.get("human_gates", {}).get("required_before", [])
        for gate in gates:
            assert "action" in gate, f"Control {cid} gate missing 'action'"
            assert "gate" in gate, f"Control {cid} gate missing 'gate'"
            assert "approver_role" in gate, (
                f"Control {cid} gate missing 'approver_role'"
            )


# ---------------------------------------------------------------------------
# Risk level enum
# ---------------------------------------------------------------------------


VALID_RISK_LEVELS = {"L0", "L1", "L2", "L3", "L4"}


def test_minimum_risk_level_valid():
    data = _load_example()
    for control in data["controls"]:
        cid = control.get("id", "<unknown>")
        level = control.get("minimum_risk_level")
        assert level in VALID_RISK_LEVELS, (
            f"Control {cid} has invalid minimum_risk_level: {level!r}"
        )


# ---------------------------------------------------------------------------
# Fail mode
# ---------------------------------------------------------------------------


def test_default_fail_mode_valid():
    data = _load_example()
    assert data.get("default_fail_mode") in ("closed", "open")


# ---------------------------------------------------------------------------
# Bounded repair loops and strict top level
# ---------------------------------------------------------------------------


def _schema_errors(instance: dict) -> list[str]:
    jsonschema = pytest.importorskip("jsonschema")
    schema = _load_schema()
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    return [error.message for error in validator.iter_errors(instance)]


def test_template_validates_with_format_checking():
    assert _schema_errors(_load_example()) == []


def test_template_declares_repair_loops_within_cap():
    loops = _load_example()["repair_loops"]
    assert 1 <= loops["attempts_per_cause"] <= 3
    assert loops["ledger"] == ".agile-v/REPAIR_LEDGER.jsonl"


@pytest.mark.parametrize("attempts", [1, 2, 3])
def test_attempts_per_cause_up_to_three_accepted(attempts):
    data = _load_example()
    data["repair_loops"]["attempts_per_cause"] = attempts
    assert _schema_errors(data) == []


@pytest.mark.parametrize("attempts", [0, 4, 10])
def test_attempts_per_cause_outside_cap_rejected(attempts):
    data = _load_example()
    data["repair_loops"]["attempts_per_cause"] = attempts
    assert _schema_errors(data), f"attempts_per_cause={attempts} must be rejected"


@pytest.mark.parametrize("route", ["halt", "escalate", "retry_once"])
def test_environment_fault_routes_accepted(route):
    data = _load_example()
    data["repair_loops"]["environment_fault_route"] = route
    assert _schema_errors(data) == []


def test_misspelled_repair_loops_rejected():
    data = _load_example()
    data["repair_loop"] = data.pop("repair_loops")
    errors = _schema_errors(data)
    assert any("repair_loop" in message for message in errors), errors


def test_unknown_top_level_key_rejected():
    data = _load_example()
    data["qualifcation"] = {"enabled": True}
    assert _schema_errors(data)


def test_minimal_matrix_without_optional_blocks_validates():
    data = _load_example()
    for key in ("effective_from", "default_log_storage", "default_retention_days", "repair_loops", "qualification"):
        data.pop(key)
    assert _schema_errors(data) == []


def test_template_copy_of_schema_is_not_shipped():
    """schemas/CONTROL_MATRIX.schema.json is the only copy; a stale duplicate drifted before."""
    assert not (ROOT / "templates" / "agile-v" / "CONTROL_MATRIX.schema.json").exists()
