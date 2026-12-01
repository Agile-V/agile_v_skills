"""Executable contracts for the Agile-V normal delivery route.

Covers requirements v2 scope/non-goals, execution plans, Definition of Done,
stage-aware trace, workflow status, operational acceptance, cycle review,
workflow profiles, extensions and routing metadata. Structural fixture checks
live in test_schemas.py; this module exercises the semantic rules and the
deterministic CLI checkers.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from contracts import workflow

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "schemas"
TRACE_FIXTURES = ROOT / "tests" / "fixtures" / "trace"
SCHEMAS = ROOT / "schemas"


def fx(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def trace_fx(name: str) -> dict:
    return json.loads((TRACE_FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def catalog() -> dict[str, dict]:
    return {entry["name"]: entry for entry in json.loads((ROOT / "catalog" / "skills.json").read_text())["skills"]}


def codes(findings: list[dict]) -> set[str]:
    return {item["code"] for item in findings}


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, text=True, capture_output=True, check=False,
    )


def template(name: str) -> dict:
    return yaml.safe_load((ROOT / "templates" / "agile-v" / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Workflow status
# ---------------------------------------------------------------------------

def test_workflow_status_positive_fixture_is_consistent() -> None:
    assert workflow.workflow_status_findings(fx("workflow_status.positive")) == []


def test_workflow_status_cannot_grant_authority_or_hide_blockers() -> None:
    instance = fx("workflow_status.positive")
    instance["authority_granted"] = True
    assert "STATUS_AUTHORITY_GRANT" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["status"] = "release_ready"
    instance["reason_codes"] = ["EVIDENCE_STALE"]
    assert "STATUS_READY_WITH_BLOCKER" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["status"] = "blocked"
    instance["reason_codes"] = []
    assert "STATUS_REASON_MISSING" in codes(workflow.workflow_status_findings(instance))


def test_workflow_status_limits_steps_and_declares_unknowns() -> None:
    instance = fx("workflow_status.positive")
    instance["next_steps"] = ["one", "two", "three", "four"]
    assert "STATUS_TOO_MANY_STEPS" in codes(workflow.workflow_status_findings(instance))

    instance = fx("workflow_status.positive")
    instance["reason_codes"] = ["UNKNOWN"]
    assert "STATUS_UNKNOWN_UNDECLARED" in codes(workflow.workflow_status_findings(instance))
    instance["unknowns"] = ["trusted provider configuration unavailable"]
    assert "STATUS_UNKNOWN_UNDECLARED" not in codes(workflow.workflow_status_findings(instance))


def test_manual_status_projection_cannot_claim_protected_effect() -> None:
    instance = fx("workflow_status.positive")
    instance["projection_source"] = "manual"
    assert "STATUS_MANUAL_ENFORCEMENT_OVERCLAIM" in codes(workflow.workflow_status_findings(instance))


# ---------------------------------------------------------------------------
# Workflow profiles and extensions
# ---------------------------------------------------------------------------

def _profile() -> dict:
    return yaml.safe_load((ROOT / "profiles" / "workflows" / "production-software.yaml").read_text())


def _packaging() -> dict[str, dict]:
    data = yaml.safe_load((ROOT / "packaging" / "agent-plugins" / "profiles.yaml").read_text())
    return {entry["name"]: entry for entry in data["profiles"]}


def test_production_workflow_profile_is_closed() -> None:
    findings = workflow.workflow_profile_findings(_profile(), catalog(), packaging_profiles=_packaging())
    assert findings == []


def test_workflow_profile_rejects_unknown_and_unapproved_draft_skills() -> None:
    profile = _profile()
    profile["stages"]["specify"].append("no-such-skill")
    assert "PROFILE_UNKNOWN_SKILL" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    profile = _profile()
    profile["stages"]["specify"].append("agile-v-aibom")
    assert "PROFILE_DRAFT_SKILL" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    profile = _profile()
    profile["preview_skills"] = [{"skill": "agile-v-aibom", "approval_required": True}]
    findings = workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging())
    assert "PROFILE_DRAFT_SKILL" not in codes(findings)
    assert "PROFILE_PREREQUISITE_MISSING" not in codes(findings)


def test_workflow_profile_requires_prerequisite_and_package_closure() -> None:
    profile = _profile()
    profile["stages"]["specify"].remove("logic-gatekeeper")
    assert "PROFILE_PREREQUISITE_MISSING" in codes(workflow.workflow_profile_findings(profile, catalog(), packaging_profiles=_packaging()))

    packaging = deepcopy(_packaging())
    packaging["agile-v-production-delivery"]["include"].remove("build-agent")
    assert "PROFILE_PACKAGE_CLOSURE" in codes(workflow.workflow_profile_findings(_profile(), catalog(), packaging_profiles=packaging))


