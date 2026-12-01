"""Reference semantics for the Agile-V workflow contracts.

This module extends the assurance semantics in ``contracts/semantics.py`` with
the deterministic checks that make the normal delivery route mechanically
checkable:

* requirements envelope v2 (scope, non-goals, acceptance coverage);
* execution plans (typed task DAG, dependency order, write/resource conflicts);
* Definition of Done policies and command results (false-green detection);
* stage-aware trace validation (Gate 1, build, Gate 2, release, operate);
* state-aware workflow status projections;
* operational acceptance records (service, library, firmware, PCB);
* cycle reviews (Evolve without goalpost moving);
* workflow profiles (route closure over the skill catalog);
* extension manifests (no permission increase, no auto-execution);
* deterministic routing metadata checks for the shared routing corpus.

Like ``contracts/semantics.py`` these functions are the single reusable
implementation of rules a JSON Schema cannot express. They evaluate records
only: no function here executes a command, performs an external action,
consumes an approval, or grants authority. A consuming runtime must re-check
and enforce a decision at the action boundary.

Findings use one shape::

    {"code": "SCOPE_MISSING_NON_GOALS", "severity": "error", "message": "...",
     "path": "scope.non_goals"}
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import posixpath
import re
from typing import Any, Iterable

RISK_ORDER = ["L0", "L1", "L2", "L3", "L4"]
CANONICAL_STAGES = ["specify", "plan", "build", "prove", "release", "operate", "evolve"]

DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
REQUIREMENT_REF_RE = re.compile(r"^REQ-[A-Z0-9-]+@[A-Za-z0-9._-]+$")
REQUIREMENT_ID_RE = re.compile(r"^REQ-[A-Z0-9-]+$")
RESOURCE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]*$")
DURATION_RE = re.compile(r"^\d+[smhd]$")
PLACEHOLDER_RE = re.compile(r"(?:\bTBD\b|\bTODO\b|\bFIXME\b|\[\.\.\.\]|<[^<>]{1,40}>)", re.IGNORECASE)
VAGUE_TERMS = (
    "fast", "slow", "secure", "safe", "easy", "simple", "user-friendly", "robust",
    "reliable", "scalable", "efficient", "flexible", "intuitive", "minimal", "appropriate",
)

# Reason codes that mean the workflow cannot advance without a human decision,
# new evidence, or a baseline change. A status projection may report them, but
# never treat them as "ready".
BLOCKING_REASON_CODES = frozenset({
    "MISSING_SCOPE", "MISSING_NON_GOALS", "FINDINGS_UNRESOLVED", "GATE_1_PENDING",
    "BASELINE_MISSING", "PLAN_PENDING", "TASK_CYCLE", "WRITE_SCOPE_OVERLAP",
    "DEPENDENCY_MISSING", "EVIDENCE_STALE", "EVIDENCE_MISSING", "EVIDENCE_CONTRADICTORY",
    "TEST_ZERO", "THRESHOLD_NOT_APPLIED", "SUBJECT_CHANGED", "APPROVAL_EXPIRED",
    "AUTHORITY_UNVERIFIED", "RISK_TRIGGER_UNSATISFIED", "OBSERVATION_PENDING",
    "ROLLBACK_MISSING", "CYCLE_REVIEW_DUE", "EFFECT_DENIED", "TRACE_GAP",
    "ORPHAN_ARTIFACT", "RELEASE_PAYLOAD_INCOMPLETE", "SIGNAL_MISSING", "INCIDENT_UNTRACED",
})

ENFORCEMENT_MODES = (
    "advisory", "prompt_only", "local_guard", "runtime_checked",
    "isolated_execution", "protected_effect",
)

WORKFLOW_STATUSES = (
    "not_initialized", "needs_classification", "draft_needed", "findings_unresolved",
    "gate_1_pending", "baseline_frozen", "plan_pending", "ready_to_build", "in_progress",
    "blocked", "verification_pending", "evidence_stale", "gate_2_pending", "release_ready",
    "operating", "evolve_due", "closed",
)

def canonical_json(value: Any) -> str:
    """Stable JSON representation used for record digests."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def record_digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def finding(code: str, message: str, *, severity: str = "error", **locator: Any) -> dict:
    item: dict[str, Any] = {"code": code, "severity": severity, "message": message}
    for key, value in locator.items():
        if value is not None:
            item[key] = value
    return item


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and bool(DIGEST_RE.fullmatch(value))


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def findings_status(findings: Iterable[dict]) -> str:
    return "rejected" if any(item.get("severity") == "error" for item in findings) else "admitted"


# ---------------------------------------------------------------------------
# Workflow status projection (schemas/WORKFLOW_STATUS.schema.json)
# ---------------------------------------------------------------------------

def workflow_status_findings(instance: dict) -> list[dict]:
    findings: list[dict] = []
    if instance.get("schema_version") != "1.0":
        findings.append(finding("STATUS_SCHEMA_VERSION", "workflow status schema_version must be '1.0'", path="schema_version"))
    if instance.get("risk_level") not in RISK_ORDER:
        findings.append(finding("STATUS_RISK_INVALID", "risk_level must be L0-L4", path="risk_level"))
    stage = instance.get("stage")
    status = instance.get("status")
    allowed_stages = {"classify", "specify", "plan", "build", "prove", "release", "operate", "evolve", "closed"}
    if stage not in allowed_stages:
        findings.append(finding("STATUS_STAGE_INVALID", f"invalid stage {stage!r}", path="stage"))
    if status not in WORKFLOW_STATUSES:
        findings.append(finding("STATUS_VALUE_INVALID", f"invalid status {status!r}", path="status"))
    reasons = instance.get("reason_codes", [])
    if not isinstance(reasons, list):
        findings.append(finding("STATUS_REASONS_TYPE", "reason_codes must be an array", path="reason_codes"))
        reasons = []
    if instance.get("authority_granted") is not False:
        findings.append(finding("STATUS_AUTHORITY_GRANT", "a status projection may not grant authority; authority_granted must be false", path="authority_granted"))
    if instance.get("enforcement_mode") not in ENFORCEMENT_MODES:
        findings.append(finding("STATUS_ENFORCEMENT_INVALID", "unknown enforcement_mode", path="enforcement_mode"))
    if status in {"blocked", "evidence_stale", "findings_unresolved", "gate_1_pending", "gate_2_pending"} and not reasons:
        findings.append(finding("STATUS_REASON_MISSING", f"{status} requires at least one reason code", path="reason_codes"))
    if status in {"release_ready", "operating", "closed"} and set(reasons) & BLOCKING_REASON_CODES:
        findings.append(finding("STATUS_READY_WITH_BLOCKER", f"{status} cannot be reported with blocking reasons {sorted(set(reasons) & BLOCKING_REASON_CODES)}", path="reason_codes"))
    steps = instance.get("next_steps", [])
    if not isinstance(steps, list):
        findings.append(finding("STATUS_STEPS_TYPE", "next_steps must be an array", path="next_steps"))
    elif len(steps) > 3:
        findings.append(finding("STATUS_TOO_MANY_STEPS", "next_steps must contain three or fewer actionable steps", path="next_steps"))
    elif status != "closed" and not steps:
        findings.append(finding("STATUS_STEPS_MISSING", "an open status requires at least one next step", path="next_steps"))
    if status != "closed" and not _non_empty_string(instance.get("next_action")):
        findings.append(finding("STATUS_NEXT_ACTION_MISSING", "next_action is required until the task is closed", path="next_action"))
    if "UNKNOWN" in reasons and not instance.get("unknowns"):
        findings.append(finding("STATUS_UNKNOWN_UNDECLARED", "reason UNKNOWN requires an unknowns list", path="unknowns"))
    if instance.get("projection_source") == "manual" and instance.get("enforcement_mode") in {
        "local_guard", "runtime_checked", "isolated_execution", "protected_effect",
    }:
        findings.append(finding(
            "STATUS_MANUAL_ENFORCEMENT_OVERCLAIM",
            "a manual projection cannot claim runtime or protected-effect enforcement",
            severity="warning",
            path="enforcement_mode",
        ))
    return findings


# ---------------------------------------------------------------------------
# Workflow profiles (profiles/workflows/*.yaml)
# ---------------------------------------------------------------------------

def workflow_profile_findings(profile: dict, skills: dict[str, dict], *, packaging_profiles: dict[str, dict] | None = None) -> list[dict]:
    findings: list[dict] = []
    if profile.get("schema_version") != "1.0":
        findings.append(finding("PROFILE_SCHEMA_VERSION", "workflow profile schema_version must be '1.0'", path="schema_version"))
    for field in ("profile", "version", "description"):
        if not _non_empty_string(profile.get(field)):
            findings.append(finding("PROFILE_FIELD_MISSING", f"{field} is required", path=field))
    always = profile.get("always_load", [])
    if not isinstance(always, list) or "agile-v-core" not in always:
        findings.append(finding("PROFILE_CORE_MISSING", "always_load must include agile-v-core", path="always_load"))
        always = [item for item in always if isinstance(item, str)] if isinstance(always, list) else []
    stages = profile.get("stages")
    if not isinstance(stages, dict):
        return findings + [finding("PROFILE_STAGES_MISSING", "stages must be an object", path="stages")]
    if set(stages) != set(CANONICAL_STAGES):
        findings.append(finding(
            "PROFILE_STAGES_INCOMPLETE",
            f"stages must be exactly {CANONICAL_STAGES}; missing={sorted(set(CANONICAL_STAGES) - set(stages))}, extra={sorted(set(stages) - set(CANONICAL_STAGES))}",
            path="stages",
        ))
    referenced: set[str] = set(always)
    for stage, members in stages.items():
        if stage not in CANONICAL_STAGES:
            continue
        if not isinstance(members, list) or not members:
            findings.append(finding("PROFILE_STAGE_EMPTY", f"stage {stage} must list at least one skill", path=f"stages.{stage}"))
            continue
        for skill in members:
            if not isinstance(skill, str):
                findings.append(finding("PROFILE_SKILL_TYPE", f"stage {stage} contains a non-string entry", path=f"stages.{stage}"))
                continue
            referenced.add(skill)
    conditional = profile.get("conditional", {})
    if conditional is not None:
        if not isinstance(conditional, dict):
            findings.append(finding("PROFILE_CONDITIONAL_TYPE", "conditional must be an object", path="conditional"))
            conditional = {}
        for group, members in conditional.items():
            if not isinstance(members, list):
                findings.append(finding("PROFILE_CONDITIONAL_GROUP", f"conditional.{group} must be an array", path=f"conditional.{group}"))
                continue
            for skill in members:
                if not isinstance(skill, str):
                    findings.append(finding("PROFILE_CONDITIONAL_SKILL", f"conditional.{group} contains a non-string entry", path=f"conditional.{group}"))
                    continue
                referenced.add(skill)
    preview = profile.get("preview_skills", [])
    if preview:
        if not isinstance(preview, list):
            findings.append(finding("PROFILE_PREVIEW_TYPE", "preview_skills must be an array", path="preview_skills"))
            preview = []
        for entry in preview:
            if not isinstance(entry, dict) or not _non_empty_string(entry.get("skill")) or entry.get("approval_required") is not True:
                findings.append(finding("PROFILE_PREVIEW_APPROVAL", "preview skills require an explicit approval_required: true entry", path="preview_skills"))
                continue
            referenced.add(entry["skill"])
    for skill in sorted(referenced):
        if skill not in skills:
            findings.append(finding("PROFILE_UNKNOWN_SKILL", f"unknown skill {skill}", skill=skill))
            continue
        entry = skills[skill]
        if entry.get("status") == "draft" and not any(item.get("skill") == skill for item in preview if isinstance(item, dict)):
            findings.append(finding("PROFILE_DRAFT_SKILL", f"draft skill {skill} is referenced without explicit preview approval", skill=skill))
        for prerequisite in entry.get("routing", {}).get("prerequisites", []):
            if prerequisite not in referenced:
                findings.append(finding(
                    "PROFILE_PREREQUISITE_MISSING",
                    f"{skill} requires {prerequisite}, which the profile does not reference",
                    skill=skill,
                ))
    domain_build = profile.get("domain_build", [])
    if domain_build:
        if not isinstance(domain_build, list):
            findings.append(finding("PROFILE_DOMAIN_TYPE", "domain_build must be an array", path="domain_build"))
        else:
            for skill in domain_build:
                if skill not in skills:
                    findings.append(finding("PROFILE_UNKNOWN_DOMAIN", f"unknown domain build skill {skill}", skill=skill))
                elif not skills[skill]["path"].startswith("domains/"):
                    findings.append(finding("PROFILE_DOMAIN_PATH", f"{skill} is not a domain build skill", skill=skill))
                else:
                    for prerequisite in skills[skill].get("routing", {}).get("prerequisites", []):
                        if prerequisite not in referenced:
                            findings.append(finding(
                                "PROFILE_PREREQUISITE_MISSING",
                                f"domain build skill {skill} requires {prerequisite}, which the profile does not reference",
                                skill=skill,
                            ))
    package = profile.get("packaging_profile")
    if package is not None:
        if packaging_profiles is None or package not in packaging_profiles:
            findings.append(finding("PROFILE_PACKAGE_MISSING", f"packaging profile {package!r} does not exist", path="packaging_profile"))
        elif packaging_profiles[package].get("channel") != "stable":
            findings.append(finding("PROFILE_PACKAGE_CHANNEL", f"packaging profile {package!r} is not stable", path="packaging_profile"))
        else:
            # Conditional skills are selected by risk/domain and may be
            # supplied by a separate package (for example the regulated
            # profile). The stable package must close over the always-loaded
            # and stage skills; it does not have to install every optional
            # high-assurance adapter.
            packaged_required = set(always) | {
                skill
                for stage, members in stages.items()
                if stage in CANONICAL_STAGES
                for skill in members
                if isinstance(skill, str)
            } | {
                item["skill"] for item in preview if isinstance(item, dict) and _non_empty_string(item.get("skill"))
            }
            packaged = set(packaging_profiles[package]["include"])
            missing = packaged_required - packaged
            if missing:
                findings.append(finding("PROFILE_PACKAGE_CLOSURE", f"packaging profile {package!r} does not include {sorted(missing)}", path="packaging_profile"))
    return findings


