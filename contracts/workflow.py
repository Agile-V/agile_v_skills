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

import hashlib
import json
import posixpath
import re
from typing import Any, Iterable

RISK_ORDER = ["L0", "L1", "L2", "L3", "L4"]
# Route stages of a workflow profile (profiles/workflows/*.yaml). ``classify``
# is the entry step performed by agile-v-core (risk classification) before
# ``specify``; profiles therefore start at ``specify``. A WORKFLOW_STATUS
# projection may additionally report ``classify`` and ``closed``
# (STATUS_STAGES). Route ``prove`` covers SCOPE-V Prove and Verify.
CANONICAL_STAGES = ["specify", "plan", "build", "prove", "release", "operate", "evolve"]

DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
REQUIREMENT_REF_RE = re.compile(r"^REQ-[A-Z0-9-]+@[A-Za-z0-9._-]+$")
REQUIREMENT_ID_RE = re.compile(r"^REQ-[A-Z0-9-]+$")
RESOURCE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]*$")
DURATION_RE = re.compile(r"^\d+[smhd]$")
# Unresolved template markers: upper-case TBD/TODO/FIXME as whole words, a
# literal "[...]", or an angle-bracket slot such as "<name>" or "<service id>"
# (not glued to a preceding letter or digit, a letter or underscore first, no
# surrounding space). Case-sensitive so
# "the todo list" and comparisons such as "p95 < 200 ms when load > 100 rps"
# are not placeholders.
PLACEHOLDER_RE = re.compile(
    r"(?:\bTBD\b|\bTODO\b|\bFIXME\b|\[\.\.\.\]|(?<![A-Za-z0-9])<[A-Za-z_](?:[A-Za-z0-9 _-]{0,37}[A-Za-z0-9_])?>)"
)
VAGUE_TERMS = (
    "fast", "slow", "secure", "safe", "easy", "simple", "user-friendly", "robust",
    "reliable", "scalable", "efficient", "flexible", "intuitive", "minimal", "appropriate",
)

# Reason codes that mean the workflow cannot advance without a human decision,
# new evidence, or a baseline change. A status projection may report them, but
# never treat them as "ready". ``UNKNOWN`` is not in this set because it is not
# a blocker by itself, but a ready status may not carry it either
# (workflow_status_findings): unknown is never passing.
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
# Requirements envelope v2 (schemas/REQUIREMENTS.v2.schema.json)
# ---------------------------------------------------------------------------

def _placeholder_in(value: str) -> str | None:
    match = PLACEHOLDER_RE.search(value)
    return match.group(0) if match else None


def _vague_terms(value: str) -> list[str]:
    lowered = value.casefold()
    return [term for term in VAGUE_TERMS if re.search(rf"\b{re.escape(term)}\b", lowered)]


def _safe_record_digest(value: Any) -> str | None:
    try:
        return record_digest(value)
    except (TypeError, ValueError):
        return None


# Legacy v1 requirement statuses accepted by the v2 envelope only with a
# declared mapping in ``migration``
# (docs/agile-v-runtime/03_CANONICAL_LIFECYCLE_CONTRACT.md § Compatibility).
LEGACY_REQUIREMENT_STATUSES = ("draft", "validated")


def requirements_scope_findings(instance: dict) -> list[dict]:
    """Check the document-level scope/non-goals contract.

    Scope is stored once per baseline. A missing non-goals declaration is an
    error, not something a consumer may backfill: historical records remain
    ``unknown`` rather than silently gaining an approved exclusion.
    """
    findings: list[dict] = []
    if not isinstance(instance, dict):
        return [finding("REQUIREMENTS_TYPE", "requirements envelope must be an object")]
    scope = instance.get("scope")
    if not isinstance(scope, dict):
        return [finding("SCOPE_MISSING", "scope object is required", path="scope")]
    objective = scope.get("objective")
    if not _non_empty_string(objective):
        findings.append(finding("SCOPE_OBJECTIVE_MISSING", "scope.objective must be a non-empty statement", path="scope.objective"))
    else:
        placeholder = _placeholder_in(objective)
        if placeholder:
            findings.append(finding("SCOPE_PLACEHOLDER", f"unresolved placeholder {placeholder!r} in scope.objective", path="scope.objective"))
    for field in ("in_scope", "non_goals"):
        values = scope.get(field)
        if not isinstance(values, list) or not values:
            findings.append(finding(
                f"SCOPE_{field.upper()}_MISSING",
                f"scope.{field} must contain at least one reviewed entry",
                path=f"scope.{field}",
            ))
            continue
        for index, value in enumerate(values):
            if not _non_empty_string(value):
                findings.append(finding("SCOPE_EMPTY_ENTRY", f"scope.{field}[{index}] is empty", path=f"scope.{field}[{index}]"))
                continue
            placeholder = _placeholder_in(value)
            if placeholder:
                findings.append(finding(
                    "SCOPE_PLACEHOLDER",
                    f"unresolved placeholder {placeholder!r} in scope.{field}[{index}]",
                    path=f"scope.{field}[{index}]",
                ))
    for field in ("affected_interfaces", "assumptions"):
        values = scope.get(field, [])
        if not isinstance(values, list):
            findings.append(finding("SCOPE_FIELD_TYPE", f"scope.{field} must be an array", path=f"scope.{field}"))
            continue
        for index, value in enumerate(values):
            if not _non_empty_string(value):
                findings.append(finding("SCOPE_EMPTY_ENTRY", f"scope.{field}[{index}] is empty", path=f"scope.{field}[{index}]"))
                continue
            placeholder = _placeholder_in(value)
            if placeholder:
                findings.append(finding(
                    "SCOPE_PLACEHOLDER",
                    f"unresolved placeholder {placeholder!r} in scope.{field}[{index}]",
                    path=f"scope.{field}[{index}]",
                ))
    rationale = scope.get("exclusions_rationale")
    if rationale is not None and not _non_empty_string(rationale):
        findings.append(finding("SCOPE_RATIONALE_EMPTY", "scope.exclusions_rationale must be non-empty when present", path="scope.exclusions_rationale"))
    declared = instance.get("scope_digest")
    if declared is not None and declared != _safe_record_digest(scope):
        findings.append(finding("SCOPE_DIGEST_MISMATCH", "scope_digest does not bind the exact scope object", path="scope_digest"))
    return findings


def requirements_v2_findings(instance: dict) -> list[dict]:
    """Deterministic lint for a REQUIREMENTS v2 envelope.

    The lint is intentionally conservative about what it can prove. It rejects
    structural ambiguity, placeholders, missing acceptance and broken lineage.
    Vague language is reported as a diagnostic (severity ``warning``) because a
    reviewer still has to decide whether a measurable constraint is material.
    """
    findings = requirements_scope_findings(instance)
    if not isinstance(instance, dict):
        return findings
    requirements = instance.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        return findings + [finding("REQUIREMENTS_MISSING", "requirements must contain at least one requirement", path="requirements")]

    legacy = [
        index for index, req in enumerate(requirements)
        if isinstance(req, dict) and isinstance(req.get("status"), str) and req["status"] in LEGACY_REQUIREMENT_STATUSES
    ]
    if legacy and not _non_empty_string(instance.get("migration")):
        findings.append(finding(
            "LEGACY_STATUS_MIGRATION_MISSING",
            f"legacy requirement status(es) {sorted({requirements[i]['status'] for i in legacy})} require a declared mapping in migration",
            path="migration",
        ))

    seen_ids: set[str] = set()
    seen_revisions: set[tuple[str, str]] = set()
    envelope_baseline = instance.get("baseline_id")
    for index, req in enumerate(requirements):
        path = f"requirements[{index}]"
        if not isinstance(req, dict):
            findings.append(finding("REQUIREMENT_TYPE", "requirement must be an object", path=path))
            continue
        req_id = req.get("id")
        revision = req.get("revision")
        if not isinstance(req_id, str) or not REQUIREMENT_ID_RE.fullmatch(req_id):
            findings.append(finding("REQUIREMENT_ID_INVALID", f"invalid requirement id {req_id!r}", path=f"{path}.id"))
        else:
            if req_id in seen_ids:
                findings.append(finding("DUPLICATE_REQUIREMENT_ID", f"duplicate requirement id {req_id}", path=f"{path}.id"))
            seen_ids.add(req_id)
        if not _non_empty_string(revision):
            findings.append(finding("REQUIREMENT_REVISION_MISSING", "revision must be non-empty", path=f"{path}.revision"))
        elif isinstance(req_id, str):
            key = (req_id, revision)
            if key in seen_revisions:
                findings.append(finding("DUPLICATE_REQUIREMENT_REVISION", f"duplicate revision {req_id}@{revision}", path=f"{path}.revision"))
            seen_revisions.add(key)
        if envelope_baseline is not None and req.get("baseline_id") != envelope_baseline:
            findings.append(finding("BASELINE_MISMATCH", "requirement baseline_id does not match the envelope", path=f"{path}.baseline_id"))
        sources = req.get("source_ids")
        if not isinstance(sources, list) or not sources:
            findings.append(finding("SOURCE_LINEAGE_MISSING", "source_ids must contain at least one lineage reference", path=f"{path}.source_ids"))
        else:
            for source_index, source in enumerate(sources):
                if not _non_empty_string(source) or _placeholder_in(str(source)):
                    findings.append(finding("SOURCE_LINEAGE_INVALID", "source lineage contains an empty or placeholder value", path=f"{path}.source_ids[{source_index}]"))
        statement = req.get("statement")
        if not _non_empty_string(statement):
            findings.append(finding("STATEMENT_MISSING", "statement must be non-empty", path=f"{path}.statement"))
        else:
            placeholder = _placeholder_in(statement)
            if placeholder:
                findings.append(finding("STATEMENT_PLACEHOLDER", f"unresolved placeholder {placeholder!r} in statement", path=f"{path}.statement"))
            vague = _vague_terms(statement)
            if vague:
                findings.append(finding(
                    "VAGUE_LANGUAGE_DIAGNOSTIC",
                    f"subjective term(s) {vague}; require an observable threshold or reviewer rationale",
                    severity="warning",
                    path=f"{path}.statement",
                ))
        acceptance = req.get("acceptance")
        if not isinstance(acceptance, list) or not acceptance:
            findings.append(finding("ACCEPTANCE_MISSING", "acceptance must contain at least one observable criterion", path=f"{path}.acceptance"))
        else:
            for acceptance_index, criterion in enumerate(acceptance):
                if not _non_empty_string(criterion):
                    findings.append(finding("ACCEPTANCE_EMPTY", "acceptance criterion is empty", path=f"{path}.acceptance[{acceptance_index}]"))
                    continue
                placeholder = _placeholder_in(criterion)
                if placeholder:
                    findings.append(finding("ACCEPTANCE_PLACEHOLDER", f"unresolved placeholder {placeholder!r} in acceptance", path=f"{path}.acceptance[{acceptance_index}]"))
                vague = _vague_terms(criterion)
                if vague:
                    findings.append(finding(
                        "VAGUE_ACCEPTANCE_DIAGNOSTIC",
                        f"subjective term(s) {vague} in acceptance; require an observable outcome",
                        severity="warning",
                        path=f"{path}.acceptance[{acceptance_index}]",
                    ))
        negative = req.get("negative_acceptance")
        if negative is not None:
            if not isinstance(negative, list) or not negative:
                findings.append(finding("NEGATIVE_ACCEPTANCE_EMPTY", "negative_acceptance must be non-empty when present", path=f"{path}.negative_acceptance"))
            else:
                for negative_index, criterion in enumerate(negative):
                    if not _non_empty_string(criterion):
                        findings.append(finding("NEGATIVE_ACCEPTANCE_EMPTY", "negative acceptance criterion is empty", path=f"{path}.negative_acceptance[{negative_index}]"))
        elif req.get("verification_method") == "test":
            findings.append(finding(
                "NEGATIVE_ACCEPTANCE_MISSING",
                "behavioral requirements should state at least one negative acceptance example",
                severity="warning",
                path=f"{path}.negative_acceptance",
            ))
        if not _non_empty_string(req.get("verification_method")):
            findings.append(finding("VERIFICATION_METHOD_MISSING", "verification_method is required", path=f"{path}.verification_method"))
        if req.get("status") == "baselined" and not _non_empty_string(req.get("baseline_id")):
            findings.append(finding("BASELINE_REFERENCE_MISSING", "a baselined requirement requires baseline_id", path=f"{path}.baseline_id"))
    return findings


def requirements_v1_findings(instance: dict) -> list[dict]:
    """Conservative checks for historical v1 requirements.

    v1 has no scope/non-goals envelope. Missing scope is reported as
    ``UNKNOWN``, never backfilled as an approved exclusion. The v1 schema
    remains the structural contract; these checks cover only the semantics a
    migration reader must preserve.
    """
    findings = [finding(
        "SCOPE_NOT_DECLARED",
        "v1 requirements have no scope/non-goals envelope; treat scope as unknown until an authorized v2 baseline exists",
        severity="warning",
        path="scope",
    )]
    if not isinstance(instance, dict):
        return findings + [finding("REQUIREMENTS_TYPE", "requirements record must be an object")]
    requirements = instance.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        return findings + [finding("REQUIREMENTS_MISSING", "requirements must contain at least one requirement", path="requirements")]
    seen: set[str] = set()
    for index, req in enumerate(requirements):
        path = f"requirements[{index}]"
        if not isinstance(req, dict):
            findings.append(finding("REQUIREMENT_TYPE", "requirement must be an object", path=path))
            continue
        req_id = req.get("id")
        if isinstance(req_id, str):
            if req_id in seen:
                findings.append(finding("DUPLICATE_REQUIREMENT_ID", f"duplicate requirement id {req_id}", path=f"{path}.id"))
            seen.add(req_id)
        if not isinstance(req.get("acceptance"), list) or not req.get("acceptance"):
            findings.append(finding("ACCEPTANCE_MISSING", "acceptance must contain at least one criterion", path=f"{path}.acceptance"))
        if not isinstance(req.get("source_ids"), list) or not req.get("source_ids"):
            findings.append(finding("SOURCE_LINEAGE_MISSING", "source_ids must contain at least one lineage reference", path=f"{path}.source_ids"))
    return findings


def lint_requirements(instance: dict) -> dict:
    findings = requirements_v2_findings(instance)
    return {
        "status": findings_status(findings),
        "scope_digest": _safe_record_digest(instance.get("scope", {})) if isinstance(instance, dict) else None,
        "errors": sum(1 for item in findings if item["severity"] == "error"),
        "warnings": sum(1 for item in findings if item["severity"] == "warning"),
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Execution plans (schemas/EXECUTION_PLAN.schema.json)
# ---------------------------------------------------------------------------

_GLOB_TOKENS = "*?["


def _has_glob(value: str) -> bool:
    return any(token in value for token in _GLOB_TOKENS)


def _normalize_relative_path(raw: Any, *, allow_dot: bool = False) -> str | None:
    """Normalize a repository-relative path; None when absolute or escaping."""
    if not _non_empty_string(raw):
        return None
    value = raw.strip()
    if value.startswith(("/", "~")) or "\\" in value or re.match(r"^[A-Za-z]:", value):
        return None
    if ".." in value.split("/"):
        return None
    normalized = posixpath.normpath(value)
    if normalized == ".":
        return normalized if allow_dot else None
    return normalized


def _normalize_scope_path(raw: Any) -> str | None:
    normalized = _normalize_relative_path(raw)
    if normalized is None:
        return None
    # A wildcard in the first segment (``*``, ``**/*.py``, ``*.py``) matches an
    # unbounded tree; reject it as a write claim. ``src/**`` stays allowed.
    if _has_glob(normalized.split("/", 1)[0]):
        return None
    return normalized


def _glob_prefix(pattern: str) -> str:
    positions = [pattern.find(token) for token in _GLOB_TOKENS if token in pattern]
    prefix = pattern[: min(positions)] if positions else pattern
    if "/" in prefix:
        prefix = prefix.rsplit("/", 1)[0]
    else:
        prefix = ""
    return prefix


def _ancestor_or_equal(left: str, right: str) -> bool:
    if left == "" or right == "":
        return True
    return left == right or left.startswith(right + "/") or right.startswith(left + "/")


def scope_paths_overlap(left: str, right: str) -> bool:
    """Conservative overlap check for two normalized write-scope entries.

    A plain path is its own base (a directory covers everything below it); a
    glob's base is the directory before its first wildcard. Two entries
    overlap when one base is an ancestor of (or equal to) the other, so every
    path a glob matches overlaps it. An empty glob base overlaps everything.
    The check never proves two globs disjoint (``src/*.py`` and ``src/*.md``
    overlap); split such scopes into separate directories or add a dependency.
    """
    if left == right:
        return True
    left_base = _glob_prefix(left) if _has_glob(left) else left
    right_base = _glob_prefix(right) if _has_glob(right) else right
    return _ancestor_or_equal(left_base, right_base)


def _plan_dependencies(node: dict) -> list[str]:
    """String task IDs from depends_on; malformed entries are reported elsewhere."""
    dependencies = node.get("depends_on", [])
    if not isinstance(dependencies, list):
        return []
    return [dependency for dependency in dependencies if isinstance(dependency, str)]


def _dependency_closure(nodes: dict[str, dict]) -> dict[str, set[str]]:
    closure: dict[str, set[str]] = {}

    def visit(node_id: str, stack: set[str]) -> set[str]:
        if node_id in closure:
            return closure[node_id]
        if node_id in stack:
            return set()
        result: set[str] = set()
        for dependency in _plan_dependencies(nodes[node_id]):
            if dependency in nodes:
                result.add(dependency)
                result |= visit(dependency, stack | {node_id})
        closure[node_id] = result
        return result

    for node_id in nodes:
        visit(node_id, set())
    return closure


def execution_plan_findings(plan: dict) -> list[dict]:
    """Check a typed execution plan: IDs, order, lineage, scope and conflicts."""
    if not isinstance(plan, dict):
        return [finding("PLAN_FIELD_TYPE", "execution plan must be an object")]
    findings: list[dict] = []
    if plan.get("schema_version") != "1.0":
        findings.append(finding("PLAN_SCHEMA_VERSION", "execution plan schema_version must be '1.0'", path="schema_version"))
    for field, label in (("plan_id", "plan_id"), ("task_id", "task_id"), ("baseline_ref", "baseline_ref")):
        if not _non_empty_string(plan.get(field)):
            findings.append(finding("PLAN_FIELD_MISSING", f"{label} is required", path=field))
    for field in ("baseline_digest", "policy_digest"):
        if not _is_digest(plan.get(field)):
            findings.append(finding("PLAN_DIGEST_INVALID", f"{field} must be a full sha256 digest", path=field))
    nodes_list = plan.get("nodes")
    if not isinstance(nodes_list, list) or not nodes_list:
        return findings + [finding("PLAN_NODES_MISSING", "nodes must contain at least one task", path="nodes")]
    nodes: dict[str, dict] = {}
    for index, node in enumerate(nodes_list):
        path = f"nodes[{index}]"
        if not isinstance(node, dict):
            findings.append(finding("PLAN_NODE_TYPE", "task node must be an object", path=path))
            continue
        node_id = node.get("id")
        if not _non_empty_string(node_id) or not re.fullmatch(r"TASK-[A-Z0-9-]+", node_id):
            findings.append(finding("PLAN_NODE_ID_INVALID", f"invalid task id {node_id!r}", path=f"{path}.id"))
            continue
        if node_id in nodes:
            findings.append(finding("DUPLICATE_TASK_ID", f"duplicate task id {node_id}", path=f"{path}.id"))
            continue
        nodes[node_id] = node
    scopes: dict[str, list[str]] = {}
    resources_by_node: dict[str, set[str]] = {}
    for index, node in enumerate(nodes_list):
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or nodes.get(node["id"]) is not node:
            continue
        node_id = node["id"]
        path = f"nodes[{index}]"
        dependencies = node.get("depends_on", [])
        if not isinstance(dependencies, list):
            findings.append(finding("DEPENDENCY_TYPE", "depends_on must be an array", path=f"{path}.depends_on"))
            dependencies = []
        for dep_index, dependency in enumerate(dependencies):
            if not isinstance(dependency, str):
                findings.append(finding("DEPENDENCY_TYPE", f"depends_on entries must be task ID strings, got {dependency!r}", path=f"{path}.depends_on[{dep_index}]"))
            elif dependency == node_id:
                findings.append(finding("SELF_DEPENDENCY", f"{node_id} depends on itself", path=f"{path}.depends_on"))
            elif dependency not in nodes:
                findings.append(finding("DEPENDENCY_MISSING", f"{node_id} depends on unknown task {dependency}", path=f"{path}.depends_on"))
        requirements = node.get("requirements")
        if not isinstance(requirements, list) or not requirements:
            if node.get("kind") != "supporting_change" or not _non_empty_string(node.get("authorization_ref")):
                findings.append(finding(
                    "REQUIREMENT_LINEAGE_MISSING",
                    f"{node_id} must reference a requirement revision or declare an authorized supporting change",
                    path=f"{path}.requirements",
                ))
        else:
            for req_index, ref in enumerate(requirements):
                if not isinstance(ref, str) or not REQUIREMENT_REF_RE.fullmatch(ref):
                    findings.append(finding(
                        "REQUIREMENT_REF_INVALID",
                        f"invalid requirement reference {ref!r}; use REQ-XXXX@revision",
                        path=f"{path}.requirements[{req_index}]",
                    ))
        write_scope = node.get("write_scope")
        normalized_scope: list[str] = []
        if not isinstance(write_scope, list) or not write_scope:
            findings.append(finding("WRITE_SCOPE_MISSING", f"{node_id} must declare a write scope", path=f"{path}.write_scope"))
        else:
            for scope_index, raw in enumerate(write_scope):
                normalized = _normalize_scope_path(raw)
                if normalized is None:
                    findings.append(finding("WRITE_SCOPE_INVALID", f"invalid or ambiguous write scope {raw!r}", path=f"{path}.write_scope[{scope_index}]"))
                else:
                    normalized_scope.append(normalized)
        scopes[node_id] = normalized_scope
        resources = node.get("resources", [])
        if not isinstance(resources, list):
            findings.append(finding("RESOURCE_TYPE", "resources must be an array", path=f"{path}.resources"))
            resources = []
        valid_resources: set[str] = set()
        for resource_index, resource in enumerate(resources):
            if not isinstance(resource, str) or not RESOURCE_RE.fullmatch(resource):
                findings.append(finding("RESOURCE_INVALID", f"invalid resource identifier {resource!r}", path=f"{path}.resources[{resource_index}]"))
            else:
                valid_resources.add(resource)
        resources_by_node[node_id] = valid_resources
        evidence = node.get("expected_evidence")
        if not isinstance(evidence, list) or not evidence:
            findings.append(finding("EXPECTED_EVIDENCE_MISSING", f"{node_id} must declare expected evidence", path=f"{path}.expected_evidence"))
            evidence = []
        elif any(not _non_empty_string(item) for item in evidence):
            findings.append(finding("PLAN_FIELD_TYPE", "expected_evidence entries must be non-empty strings", path=f"{path}.expected_evidence"))
        budget = node.get("budget", {})
        if budget is not None:
            if not isinstance(budget, dict):
                findings.append(finding("BUDGET_TYPE", "budget must be an object", path=f"{path}.budget"))
            else:
                if "attempts" in budget and (not _is_int(budget["attempts"]) or budget["attempts"] < 1):
                    findings.append(finding("BUDGET_INVALID", "budget.attempts must be a positive integer", path=f"{path}.budget.attempts"))
                for key in ("minutes", "tokens"):
                    if key in budget and (not _is_int(budget[key]) or budget[key] < 0):
                        findings.append(finding("BUDGET_INVALID", f"budget.{key} must be a non-negative integer", path=f"{path}.budget.{key}"))
        if "test_execution" in evidence and "observed_test_outcome" not in evidence:
            findings.append(finding(
                "TEST_OUTCOME_MISSING",
                "test execution alone is not proof of an observed outcome; add observed_test_outcome",
                severity="warning",
                path=f"{path}.expected_evidence",
            ))

    # Cycle detection and dependency closure.
    closure = _dependency_closure(nodes)
    visiting: set[str] = set()
    visited: set[str] = set()

    def detect_cycle(node_id: str, trail: list[str]) -> None:
        if node_id in visited:
            return
        if node_id in visiting:
            findings.append(finding("TASK_CYCLE", f"dependency cycle: {' -> '.join(trail + [node_id])}", path="nodes"))
            return
        visiting.add(node_id)
        for dependency in _plan_dependencies(nodes[node_id]):
            if dependency in nodes:
                detect_cycle(dependency, trail + [node_id])
        visiting.discard(node_id)
        visited.add(node_id)

    for node_id in nodes:
        detect_cycle(node_id, [])

    # Parallel write/resource conflicts: overlapping scope is allowed only when
    # one task is a (transitive) dependency of the other.
    ids = list(nodes)
    for left_index, left_id in enumerate(ids):
        left_scope = scopes.get(left_id, [])
        left_resources = resources_by_node.get(left_id, set())
        for right_id in ids[left_index + 1:]:
            if right_id in closure.get(left_id, set()) or left_id in closure.get(right_id, set()):
                continue
            right_scope = scopes.get(right_id, [])
            for left_path in left_scope:
                for right_path in right_scope:
                    if scope_paths_overlap(left_path, right_path):
                        findings.append(finding(
                            "WRITE_SCOPE_OVERLAP",
                            f"independent tasks {left_id} and {right_id} both write {left_path} / {right_path}",
                            path="nodes",
                        ))
            right_resources = resources_by_node.get(right_id, set())
            for resource in sorted(left_resources & right_resources):
                findings.append(finding(
                    "RESOURCE_CONFLICT",
                    f"independent tasks {left_id} and {right_id} both claim resource {resource}",
                    path="nodes",
                ))
    return findings


def execution_plan_digest(plan: dict) -> str:
    return record_digest(plan)


def execution_plan_frontier(plan: dict, completed: Iterable[str] = ()) -> list[str]:
    """Return task IDs whose dependencies are all completed, in stable order.

    Malformed nodes (not an object, no string ID, depends_on not an array) are
    never schedulable; run ``execution_plan_findings`` for the reason.
    """
    if not isinstance(plan, dict) or not isinstance(plan.get("nodes"), list):
        return []
    completed_set = {item for item in completed if isinstance(item, str)}
    frontier = []
    for node in plan["nodes"]:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str):
            continue
        node_id = node["id"]
        dependencies = node.get("depends_on", [])
        if node_id in completed_set or not isinstance(dependencies, list):
            continue
        if all(isinstance(dep, str) and dep in completed_set for dep in dependencies):
            frontier.append(node_id)
    return frontier


# ---------------------------------------------------------------------------
# Definition of Done policy and command results
# ---------------------------------------------------------------------------

DOD_OPERATORS = {
    "ge": lambda value, threshold: value >= threshold,
    "gt": lambda value, threshold: value > threshold,
    "le": lambda value, threshold: value <= threshold,
    "lt": lambda value, threshold: value < threshold,
    "eq": lambda value, threshold: value == threshold,
    "neq": lambda value, threshold: value != threshold,
}
DOD_KINDS = ("command", "inspection", "measurement", "manual")
DOD_CATEGORIES = ("test", "build", "security", "quality", "operational", "inspection", "measurement")
DOD_RESULT_STATUSES = ("pass", "fail", "skipped", "error")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _dod_required(check: dict, risk_level: Any) -> bool:
    """A check is required when its required_for list contains the policy risk level."""
    required_for = check.get("required_for", RISK_ORDER)
    if risk_level not in RISK_ORDER or not isinstance(required_for, list):
        return True
    return risk_level in required_for


def dod_policy_findings(policy: dict) -> list[dict]:
    if not isinstance(policy, dict):
        return [finding("DOD_FIELD_TYPE", "Definition of Done policy must be an object")]
    findings: list[dict] = []
    if policy.get("schema_version") != "1.0":
        findings.append(finding("DOD_SCHEMA_VERSION", "Definition of Done schema_version must be '1.0'", path="schema_version"))
    for field in ("policy_id", "baseline_ref", "owner_role"):
        if not _non_empty_string(policy.get(field)):
            findings.append(finding("DOD_FIELD_MISSING", f"{field} is required", path=field))
    risk_level = policy.get("risk_level")
    if risk_level not in RISK_ORDER:
        findings.append(finding("DOD_RISK_INVALID", "risk_level must be L0-L4", path="risk_level"))
    checks = policy.get("checks")
    if not isinstance(checks, list) or not checks:
        return findings + [finding("DOD_CHECKS_MISSING", "checks must contain at least one check", path="checks")]
    seen: set[str] = set()
    behavioral = 0
    for index, check in enumerate(checks):
        path = f"checks[{index}]"
        if not isinstance(check, dict):
            findings.append(finding("DOD_CHECK_TYPE", "check must be an object", path=path))
            continue
        check_id = check.get("id")
        if not _non_empty_string(check_id) or not re.fullmatch(r"DOD-[A-Z0-9-]+", check_id):
            findings.append(finding("DOD_CHECK_ID_INVALID", f"invalid check id {check_id!r}", path=f"{path}.id"))
        elif check_id in seen:
            findings.append(finding("DOD_CHECK_DUPLICATE", f"duplicate check id {check_id}", path=f"{path}.id"))
        else:
            seen.add(check_id)
        kind = check.get("kind")
        if not isinstance(kind, str) or kind not in DOD_KINDS:
            findings.append(finding("DOD_CHECK_KIND_INVALID", f"invalid check kind {kind!r}", path=f"{path}.kind"))
        category = check.get("category")
        if not isinstance(category, str) or category not in DOD_CATEGORIES:
            findings.append(finding("DOD_CHECK_CATEGORY_INVALID", f"invalid check category {category!r}", path=f"{path}.category"))
        if kind == "command":
            command = check.get("command")
            if not isinstance(command, dict) or not isinstance(command.get("argv"), list) or not command["argv"]:
                findings.append(finding("DOD_COMMAND_MISSING", "command checks require a non-empty argv array (never a shell string)", path=f"{path}.command.argv"))
            else:
                for arg_index, arg in enumerate(command["argv"]):
                    if not isinstance(arg, str) or not arg.strip():
                        findings.append(finding("DOD_COMMAND_ARG_INVALID", "argv entries must be non-empty strings", path=f"{path}.command.argv[{arg_index}]"))
                if command.get("shell") is True:
                    findings.append(finding("DOD_SHELL_DISALLOWED", "shell execution is not allowed; pass an argv array", path=f"{path}.command.shell"))
                if "cwd" in command and (_normalize_relative_path(command["cwd"], allow_dot=True) is None or _has_glob(command["cwd"])):
                    findings.append(finding("DOD_CWD_INVALID", f"command.cwd {command['cwd']!r} must be a relative path inside the workspace", path=f"{path}.command.cwd"))
        allow_write_scope = check.get("allow_write_scope", [])
        if not isinstance(allow_write_scope, list):
            findings.append(finding("DOD_WRITE_SCOPE_TYPE", "allow_write_scope must be an array", path=f"{path}.allow_write_scope"))
        else:
            for scope_index, raw in enumerate(allow_write_scope):
                if _normalize_scope_path(raw) is None:
                    findings.append(finding("DOD_WRITE_SCOPE_INVALID", f"invalid or ambiguous allow_write_scope entry {raw!r}", path=f"{path}.allow_write_scope[{scope_index}]"))
        expected = check.get("expected", {})
        if not isinstance(expected, dict):
            findings.append(finding("DOD_EXPECTED_TYPE", "expected must be an object", path=f"{path}.expected"))
            expected = {}
        for key in ("exit_code", "max_failed"):
            if key in expected and not _is_int(expected[key]):
                findings.append(finding("DOD_EXPECTED_TYPE", f"expected.{key} must be an integer", path=f"{path}.expected.{key}"))
        if "max_failed" in expected and _is_int(expected["max_failed"]) and expected["max_failed"] < 0:
            findings.append(finding("DOD_EXPECTED_TYPE", "expected.max_failed must be >= 0", path=f"{path}.expected.max_failed"))
        if category == "test":
            if kind != "command":
                findings.append(finding("DOD_TEST_KIND_INVALID", "test checks must be kind 'command'; a manual or inspection step cannot count executed tests", path=f"{path}.kind"))
            selector = check.get("selector")
            if not isinstance(selector, list) or not selector or any(not _non_empty_string(item) for item in selector):
                findings.append(finding("DOD_TEST_SELECTOR_MISSING", "test checks require an explicit selector", path=f"{path}.selector"))
            minimum = expected.get("min_executed")
            if minimum is None:
                findings.append(finding("DOD_MIN_EXECUTED_MISSING", "test checks must declare expected.min_executed >= 1", path=f"{path}.expected.min_executed"))
            elif not _is_int(minimum) or minimum < 1:
                findings.append(finding("DOD_ZERO_TEST_ALLOWED", "expected.min_executed must be at least 1", path=f"{path}.expected.min_executed"))
        thresholds = check.get("thresholds", [])
        if not isinstance(thresholds, list):
            findings.append(finding("DOD_THRESHOLD_TYPE", "thresholds must be an array", path=f"{path}.thresholds"))
            thresholds = []
        else:
            for threshold_index, threshold in enumerate(thresholds):
                tpath = f"{path}.thresholds[{threshold_index}]"
                if not isinstance(threshold, dict):
                    findings.append(finding("DOD_THRESHOLD_INVALID", "threshold must be an object", path=tpath))
                    continue
                if not _non_empty_string(threshold.get("metric")):
                    findings.append(finding("DOD_THRESHOLD_METRIC", "threshold.metric is required", path=f"{tpath}.metric"))
                operator = threshold.get("operator")
                if not isinstance(operator, str) or operator not in DOD_OPERATORS:
                    findings.append(finding("DOD_THRESHOLD_OPERATOR", "threshold.operator must be ge/gt/le/lt/eq/neq", path=f"{tpath}.operator"))
                if not _is_number(threshold.get("value")):
                    findings.append(finding("DOD_THRESHOLD_VALUE", "threshold.value must be numeric", path=f"{tpath}.value"))
                if "unit" in threshold and not isinstance(threshold["unit"], str):
                    findings.append(finding("DOD_THRESHOLD_INVALID", "threshold.unit must be a string", path=f"{tpath}.unit"))
        if kind == "measurement" and not any(isinstance(item, dict) for item in thresholds):
            findings.append(finding("DOD_MEASUREMENT_THRESHOLD_MISSING", "measurement checks require at least one threshold; an unchecked measurement cannot pass", path=f"{path}.thresholds"))
        required_for = check.get("required_for", RISK_ORDER)
        if not isinstance(required_for, list) or not required_for or any(not isinstance(level, str) or level not in RISK_ORDER for level in required_for):
            findings.append(finding("DOD_REQUIRED_FOR_INVALID", "required_for must be a non-empty list of L0-L4", path=f"{path}.required_for"))
        if _dod_required(check, risk_level) and ((category == "test" and kind == "command") or kind == "measurement"):
            behavioral += 1
        if not _non_empty_string(check.get("description")):
            findings.append(finding("DOD_DESCRIPTION_MISSING", "check.description is required", path=f"{path}.description"))
    if behavioral == 0:
        findings.append(finding("DOD_NO_BEHAVIORAL_CHECK", "at least one test command or measurement check must be required at the policy risk level; a build-only DoD cannot prove behavior"))
    return findings


def _measurement_map(item: dict, check_id: str, path: str) -> tuple[list[dict], dict[str, dict]]:
    findings: list[dict] = []
    measurements = item.get("measurements", [])
    if not isinstance(measurements, list):
        return [finding("DOD_MEASUREMENT_TYPE", "measurements must be an array", path=f"{path}.measurements")], {}
    mapping: dict[str, dict] = {}
    for index, entry in enumerate(measurements):
        if not isinstance(entry, dict) or not _non_empty_string(entry.get("name")) or not _is_number(entry.get("value")):
            findings.append(finding("DOD_MEASUREMENT_TYPE", "measurement needs a name and a numeric value", path=f"{path}.measurements[{index}]"))
            continue
        name = entry["name"]
        if name in mapping:
            findings.append(finding("DOD_MEASUREMENT_DUPLICATE", f"{check_id}: measurement {name!r} recorded more than once", path=f"{path}.measurements[{index}]", metric=name))
            continue
        mapping[name] = entry
    return findings, mapping


def _thresholds_for(check: dict, measurements: dict[str, dict], path: str | None = None) -> list[dict]:
    findings: list[dict] = []
    for threshold in check.get("thresholds", []):
        if not isinstance(threshold, dict):
            continue
        metric = threshold.get("metric")
        if not isinstance(metric, str):
            continue
        if metric not in measurements:
            findings.append(finding("THRESHOLD_NOT_APPLIED", f"measurement {metric!r} missing for check {check.get('id')}", path=path, metric=metric))
            continue
        measurement = measurements[metric]
        if "unit" in threshold and measurement.get("unit") != threshold["unit"]:
            findings.append(finding(
                "THRESHOLD_UNIT_MISMATCH",
                f"{metric}: measured unit {measurement.get('unit')!r} does not match threshold unit {threshold['unit']!r}",
                path=path, metric=metric,
            ))
            continue
        operator = threshold.get("operator")
        comparator = DOD_OPERATORS.get(operator) if isinstance(operator, str) else None
        if comparator is None:
            findings.append(finding("THRESHOLD_OPERATOR_INVALID", f"unknown operator {operator!r}", path=path, metric=metric))
            continue
        if not comparator(measurement["value"], threshold.get("value")):
            findings.append(finding(
                "THRESHOLD_FAILED",
                f"{metric}={measurement['value']} does not satisfy {operator} {threshold.get('value')}",
                path=path, metric=metric,
            ))
    return findings


def dod_result_findings(policy: dict, result: dict, *, current_subject_digest: str | None = None) -> list[dict]:
    """Evaluate recorded command results against a DoD policy.

    Detects zero-test passes, false greens (exit code, failed tests), required
    checks that did not pass, results bound to another policy, baseline, task
    or subject, changed subjects, missing measurements and applied thresholds.
    ``current_subject_digest`` defaults to the result's own ``subject_digest``.
    An invalid policy yields one ``DOD_POLICY_INVALID`` finding; run
    ``dod_policy_findings`` for the details.
    """
    policy_findings = dod_policy_findings(policy)
    policy_errors = sum(1 for item in policy_findings if item["severity"] == "error")
    if policy_errors:
        return [finding("DOD_POLICY_INVALID", f"the Definition of Done policy has {policy_errors} error(s); results cannot be evaluated", errors=policy_errors)]
    if not isinstance(result, dict):
        return [finding("DOD_RESULT_TYPE", "Definition of Done result must be an object")]
    findings: list[dict] = []
    for field, code in (("policy_id", "DOD_POLICY_MISMATCH"), ("baseline_ref", "BASELINE_MISMATCH"), ("task_id", "TASK_MISMATCH")):
        if field == "task_id" and "task_id" not in policy:
            continue
        if result.get(field) != policy.get(field):
            findings.append(finding(code, f"result {field} {result.get(field)!r} does not match policy {field} {policy.get(field)!r}", path=field))
    subject = result.get("subject_digest")
    if not _is_digest(subject):
        findings.append(finding("DOD_SUBJECT_MISSING", "result.subject_digest must be a full sha256 digest", path="subject_digest"))
    if current_subject_digest is None:
        current_subject_digest = subject if _is_digest(subject) else None
    elif subject != current_subject_digest:
        findings.append(finding("STALE_RESULT", "result subject_digest does not match the current subject", path="subject_digest"))
    checks = {check["id"]: check for check in policy["checks"]}
    risk_level = policy["risk_level"]
    results = result.get("results")
    if not isinstance(results, list):
        return findings + [finding("DOD_RESULTS_MISSING", "results must contain the recorded check outcomes", path="results")]
    seen: set[str] = set()
    for index, item in enumerate(results):
        path = f"results[{index}]"
        if not isinstance(item, dict):
            findings.append(finding("DOD_RESULT_TYPE", "result must be an object", path=path))
            continue
        check_id = item.get("check_id")
        if not isinstance(check_id, str) or check_id not in checks:
            findings.append(finding("DOD_UNKNOWN_CHECK", f"result for unknown check {check_id!r}", path=f"{path}.check_id"))
            continue
        if check_id in seen:
            findings.append(finding("DOD_DUPLICATE_RESULT", f"duplicate result for {check_id}", path=f"{path}.check_id"))
            continue
        seen.add(check_id)
        check = checks[check_id]
        required = _dod_required(check, risk_level)
        status = item.get("status")
        if not isinstance(status, str) or status not in DOD_RESULT_STATUSES:
            findings.append(finding("DOD_RESULT_STATUS", f"invalid result status {status!r}", path=f"{path}.status"))
        before = item.get("subject_digest_before")
        after = item.get("subject_digest_after")
        if before != after:
            findings.append(finding("SUBJECT_CHANGED", f"{check_id}: subject digest changed during execution", path=path))
        if current_subject_digest is not None and current_subject_digest not in (before, after):
            findings.append(finding("STALE_RESULT", f"{check_id}: result subject does not match the current subject", path=path))
        if status == "pass":
            expected = check.get("expected", {}) if isinstance(check.get("expected"), dict) else {}
            exit_code = item.get("exit_code")
            expected_exit = expected.get("exit_code", 0 if check.get("kind") == "command" else None)
            if expected_exit is not None:
                if not _is_int(exit_code):
                    findings.append(finding("UNKNOWN_EXIT_CODE", f"{check_id}: pass claimed without a recorded exit code", path=path))
                elif exit_code != expected_exit:
                    findings.append(finding("FALSE_GREEN", f"{check_id}: pass claimed with exit code {exit_code}, expected {expected_exit}", path=path))
            executed = item.get("executed_tests")
            minimum = expected.get("min_executed")
            if minimum is not None:
                if not _is_int(executed):
                    findings.append(finding("UNKNOWN_TEST_COUNT", f"{check_id}: executed_tests missing for a zero-test guard", path=path))
                elif executed < minimum:
                    findings.append(finding("TEST_ZERO", f"{check_id}: {executed} tests executed, minimum is {minimum}", path=path))
            failed = item.get("failed_tests")
            maximum = expected.get("max_failed")
            if failed is not None and not _is_int(failed):
                findings.append(finding("UNKNOWN_FAILED_COUNT", f"{check_id}: failed_tests must be an integer", path=path))
            elif failed is None and maximum is not None:
                findings.append(finding("UNKNOWN_FAILED_COUNT", f"{check_id}: failed_tests missing while expected.max_failed is declared", path=path))
            elif failed is not None and failed > (maximum if maximum is not None else 0):
                findings.append(finding("TEST_FAILURES_EXCEEDED", f"{check_id}: pass claimed with {failed} failed tests, maximum is {maximum or 0}", path=path))
            if item.get("skipped_tests"):
                findings.append(finding("TEST_SELECTION_INCOMPLETE", f"{check_id}: {item.get('skipped_tests')} required tests skipped", path=path))
            measurement_findings, measurement_map = _measurement_map(item, check_id, path)
            findings.extend(measurement_findings)
            findings.extend(_thresholds_for(check, measurement_map, path))
        elif status in DOD_RESULT_STATUSES:
            if not required:
                findings.append(finding("OPTIONAL_CHECK_NOT_PASSED", f"{check_id}: check not required at {risk_level} ended {status}", severity="warning", path=path))
            elif status == "fail":
                findings.append(finding("CHECK_FAILED", f"{check_id}: check failed", path=path))
            else:
                findings.append(finding("REQUIRED_CHECK_NOT_EXECUTED", f"{check_id}: required check ended {status}", path=path))
        if not _non_empty_string(item.get("evidence_ref")):
            findings.append(finding("EVIDENCE_MISSING", f"{check_id}: result has no evidence reference", path=path))
    for check_id, check in checks.items():
        if check_id not in seen and _dod_required(check, risk_level):
            findings.append(finding("MISSING_CHECK", f"no result recorded for required check {check_id}", check_id=check_id))
    return findings


def dod_status(policy: dict, result: dict, *, current_subject_digest: str | None = None) -> dict:
    findings = dod_result_findings(policy, result, current_subject_digest=current_subject_digest)
    return {
        "status": findings_status(findings),
        "findings": findings,
        "errors": sum(1 for item in findings if item["severity"] == "error"),
    }


# ---------------------------------------------------------------------------
# Stage-aware trace validation (schemas/TRACE_GRAPH.schema.json)
# ---------------------------------------------------------------------------

TRACE_STAGES = ("gate_1", "build", "gate_2", "release", "operate")
# Kept equal to schemas/TRACE_GRAPH.schema.json (tests/test_workflow_semantics_plan_dod_trace.py).
TRACE_NODE_TYPES = frozenset({
    "source", "goal", "observation", "threat", "law", "requirement", "finding", "approval", "risk",
    "control", "claim", "assumption", "artifact", "test_case", "verification", "validation",
    "evidence", "baseline", "release", "incident", "signal", "change_request", "qualification_plan",
    "system_description", "system_baseline", "qualification_protocol", "qualification_execution",
    "qualification_deviation", "qualification_report", "qualification_summary",
    "requalification_assessment", "qualification_subject", "qualification_stage",
})
TRACE_RELATIONS = frozenset({
    "derived_from", "satisfies", "mitigates", "verified_by", "executed_as", "evidenced_by",
    "validated_by", "included_in", "triggers", "challenges", "resolved_by", "approves", "includes",
    "supported_by", "bounded_by", "implements", "verifies", "evaluates", "governs", "identifies",
    "executes_against", "qualifies", "executes", "produces", "deviates_from", "reports_on",
    "releases", "evaluates_change_to",
})
TRACE_ORIGIN_TYPES = frozenset({"source", "goal", "observation", "threat", "law"})
# relation -> (allowed source node types, allowed target node types); None = any.
TRACE_EDGE_ENDPOINT_TYPES: dict[str, tuple[frozenset | None, frozenset | None]] = {
    "derived_from": (None, TRACE_ORIGIN_TYPES),
    "includes": (frozenset({"baseline", "release"}), None),
    "included_in": (None, frozenset({"release"})),
    "triggers": (None, frozenset({"signal"})),
    "implements": (frozenset({"artifact"}), frozenset({"requirement"})),
    "verifies": (frozenset({"test_case"}), frozenset({"requirement"})),
    "evaluates": (frozenset({"verification"}), frozenset({"artifact", "test_case"})),
    "evaluates_change_to": (frozenset({"change_request"}), frozenset({"requirement", "artifact"})),
}


def _trace_records(graph: Any) -> tuple[list[dict], dict[str, dict], list[dict]]:
    """Return (findings, nodes by first ID, well-formed edges) without raising."""
    findings: list[dict] = []
    if not isinstance(graph, dict):
        return [finding("TRACE_RECORD_INVALID", "trace graph must be an object")], {}, []
    raw_nodes = graph.get("nodes", [])
    raw_edges = graph.get("edges", [])
    if not isinstance(raw_nodes, list):
        findings.append(finding("TRACE_RECORD_INVALID", "nodes must be an array", path="nodes"))
        raw_nodes = []
    if not isinstance(raw_edges, list):
        findings.append(finding("TRACE_RECORD_INVALID", "edges must be an array", path="edges"))
        raw_edges = []
    nodes: dict[str, dict] = {}
    for index, node in enumerate(raw_nodes):
        path = f"nodes[{index}]"
        if not isinstance(node, dict) or not _non_empty_string(node.get("id")):
            findings.append(finding("TRACE_RECORD_INVALID", "node must be an object with a string id", path=path))
            continue
        node_id = node["id"]
        if node_id in nodes:
            findings.append(finding("TRACE_DUPLICATE_NODE_ID", f"duplicate node id {node_id}; the first declaration is used", path=f"{path}.id", node=node_id))
            continue
        node_type = node.get("type")
        if not isinstance(node_type, str) or node_type not in TRACE_NODE_TYPES:
            findings.append(finding("TRACE_NODE_TYPE_INVALID", f"{node_id} has unknown node type {node_type!r}", path=f"{path}.type", node=node_id))
        nodes[node_id] = node
    edges: list[dict] = []
    for index, edge in enumerate(raw_edges):
        path = f"edges[{index}]"
        if not isinstance(edge, dict) or not all(isinstance(edge.get(key), str) for key in ("source", "target", "relation")):
            findings.append(finding("TRACE_RECORD_INVALID", "edge must be an object with string source, target and relation", path=path))
            continue
        if edge["relation"] not in TRACE_RELATIONS:
            findings.append(finding("TRACE_RELATION_INVALID", f"unknown relation {edge['relation']!r}", path=f"{path}.relation"))
        edges.append(edge)
    return findings, nodes, edges


def _edge_findings(nodes: dict[str, dict], edges: list[dict]) -> tuple[list[dict], list[dict]]:
    """Check endpoints, endpoint types and revision agreement; return (findings, valid edges)."""
    findings: list[dict] = []
    valid: list[dict] = []
    for edge in edges:
        source, target, relation = edge["source"], edge["target"], edge["relation"]
        label = f"{relation} edge {source} -> {target}"
        if source not in nodes or target not in nodes:
            findings.append(finding("TRACE_ENDPOINT_MISSING", f"{label} references an undeclared node", path="edges"))
            continue
        ok = True
        source_types, target_types = TRACE_EDGE_ENDPOINT_TYPES.get(relation, (None, None))
        if source_types is not None and nodes[source].get("type") not in source_types:
            findings.append(finding("TRACE_EDGE_TYPE_INVALID", f"{label}: source type {nodes[source].get('type')!r} not in {sorted(source_types)}", path="edges"))
            ok = False
        if target_types is not None and nodes[target].get("type") not in target_types:
            findings.append(finding("TRACE_EDGE_TYPE_INVALID", f"{label}: target type {nodes[target].get('type')!r} not in {sorted(target_types)}", path="edges"))
            ok = False
        if ok and relation in {"implements", "verifies"}:
            requirement = nodes[target]
            if edge.get("requirement_revision") != requirement.get("revision") or edge.get("baseline_id") != requirement.get("baseline_id"):
                findings.append(finding(
                    "TRACE_REVISION_MISMATCH",
                    f"{label} names revision {edge.get('requirement_revision')!r} / {edge.get('baseline_id')!r}, "
                    f"requirement is {requirement.get('revision')!r} / {requirement.get('baseline_id')!r}",
                    path="edges",
                ))
                ok = False
        if ok:
            valid.append(edge)
    return findings, valid


def _pairs(edges: list[dict], relation: str) -> set[tuple[str, str]]:
    return {(edge["source"], edge["target"]) for edge in edges if edge["relation"] == relation}


def _of_type(nodes: dict[str, dict], node_type: str) -> dict[str, dict]:
    return {node_id: node for node_id, node in nodes.items() if node.get("type") == node_type}


def trace_graph_findings(graph: dict, stage: str) -> list[dict]:
    """Validate the lineage required at a lifecycle stage.

    A complete graph never proves semantic satisfaction. These checks only
    answer whether the required typed lineage exists for the stage. Edges with
    a wrong endpoint type or revision are reported and never satisfy a stage
    requirement.
    """
    if stage not in TRACE_STAGES:
        return [finding("TRACE_STAGE_INVALID", f"unknown trace stage {stage!r}", stage=stage)]
    findings, nodes, raw_edges = _trace_records(graph)
    if not nodes:
        return findings + [finding("TRACE_NODES_MISSING", "trace graph has no nodes")]
    edge_findings, edges = _edge_findings(nodes, raw_edges)
    findings.extend(edge_findings)
    requirements = _of_type(nodes, "requirement")
    artifacts = _of_type(nodes, "artifact")
    tests = _of_type(nodes, "test_case")
    verifications = _of_type(nodes, "verification")
    releases = _of_type(nodes, "release")
    signals = _of_type(nodes, "signal")
    incidents = _of_type(nodes, "incident")
    change_requests = _of_type(nodes, "change_request")
    baselined = {
        req_id for req_id, req in requirements.items()
        if req.get("state") == "baselined" and _non_empty_string(req.get("baseline_id"))
    }

    if stage == "gate_1":
        derived_from = _pairs(edges, "derived_from")
        for req_id, req in requirements.items():
            if not any(source == req_id for source, _ in derived_from):
                findings.append(finding(
                    "REQUIREMENT_SOURCE_MISSING",
                    f"{req_id} has no derived_from lineage to a known source, goal, observation, threat or law",
                    node=req_id,
                ))
            if req.get("state") in {"draft", "draft_persisted"}:
                findings.append(finding(
                    "REQUIREMENT_STILL_DRAFT",
                    f"{req_id} is still {req.get('state')}; a Gate 1 package contains the reviewed revision",
                    node=req_id,
                ))
        return findings

    if not baselined and stage in {"build", "gate_2"}:
        findings.append(finding("BASELINE_MISSING", f"no baselined requirement node is available at {stage}"))

    if stage == "build":
        includes = {(source, target) for source, target in _pairs(edges, "includes") if nodes[source].get("type") == "baseline"}
        for req_id in sorted(baselined):
            if not any(target == req_id for _, target in includes):
                findings.append(finding("BASELINE_INCLUSION_MISSING", f"{req_id} is not included by a baseline node", node=req_id))
        for artifact_id, artifact in artifacts.items():
            if artifact.get("state") in {"draft", "draft_persisted"}:
                findings.append(finding("BUILD_ARTIFACT_NOT_FINAL", f"{artifact_id} is still a draft artifact", node=artifact_id))
        return findings

    if stage == "gate_2":
        # Only lineage to a baselined requirement counts; a draft target is no lineage.
        implements = {(s, t) for s, t in _pairs(edges, "implements") if t in baselined}
        verifies = {(s, t) for s, t in _pairs(edges, "verifies") if t in baselined}
        maintenance = {
            source for source, target in _pairs(edges, "satisfies")
            if nodes[target].get("type") == "change_request" and nodes[target].get("state") in {"approved", "baselined"}
        }
        for req_id in sorted(baselined):
            if not any(target == req_id for _, target in implements):
                findings.append(finding("REQUIREMENT_NOT_IMPLEMENTED", f"{req_id} has no artifact implements edge", node=req_id))
            if not any(target == req_id for _, target in verifies):
                findings.append(finding("REQUIREMENT_NOT_TESTED", f"{req_id} has no test_case verifies edge", node=req_id))
        for artifact_id in artifacts:
            if not any(source == artifact_id for source, _ in implements) and artifact_id not in maintenance:
                findings.append(finding(
                    "ORPHAN_ARTIFACT",
                    f"{artifact_id} implements no baselined requirement and satisfies no approved change request",
                    node=artifact_id,
                ))
        for test_id in tests:
            if not any(source == test_id for source, _ in verifies):
                findings.append(finding("ORPHAN_TEST", f"{test_id} does not verify any baselined requirement", node=test_id))
        evaluates = _pairs(edges, "evaluates")
        for verification_id in verifications:
            if not any(source == verification_id for source, _ in evaluates):
                findings.append(finding("VERIFICATION_NOT_BOUND", f"{verification_id} does not evaluate an artifact or test case", node=verification_id))
        evidenced_by = _pairs(edges, "evidenced_by")
        for artifact_id in artifacts:
            if not any(source == artifact_id for source, _ in evidenced_by):
                findings.append(finding(
                    "ARTIFACT_EVIDENCE_MISSING",
                    f"{artifact_id} has no evidenced_by edge to an evidence or verification node",
                    severity="warning",
                    node=artifact_id,
                ))
        return findings

    triggers = _pairs(edges, "triggers")

    if stage == "release":
        if not releases:
            findings.append(finding("RELEASE_NODE_MISSING", "no release node exists to bind the release payload"))
        included_in = _pairs(edges, "included_in")
        release_includes = {(s, t) for s, t in _pairs(edges, "includes") if nodes[s].get("type") == "release"}
        for artifact_id in artifacts:
            if not any(source == artifact_id for source, _ in included_in) and not any(
                target == artifact_id for _, target in release_includes
            ):
                findings.append(finding("RELEASE_PAYLOAD_INCOMPLETE", f"{artifact_id} is not included in a release payload", node=artifact_id))
        for release_id in releases:
            if not any(source == release_id for source, _ in triggers):
                findings.append(finding("RELEASE_SIGNAL_MISSING", f"{release_id} triggers no monitored signal", node=release_id))
        return findings

    if stage == "operate":
        evidenced_by = _pairs(edges, "evidenced_by")
        identifies = {(s, t) for s, t in _pairs(edges, "identifies") if nodes[t].get("type") in {"change_request", "finding"}}
        evaluates_change_to = _pairs(edges, "evaluates_change_to")
        for release_id in releases:
            if not any(source == release_id for source, _ in triggers):
                findings.append(finding("OBSERVATION_MISSING", f"{release_id} has no expected signal", node=release_id))
        for signal_id in signals:
            if not any(source == signal_id for source, _ in evidenced_by):
                findings.append(finding(
                    "SIGNAL_READING_PENDING",
                    f"{signal_id} has no observed reading; pending is not the same as passing",
                    severity="warning",
                    node=signal_id,
                ))
        for incident_id in incidents:
            if not any(source == incident_id for source, _ in identifies):
                findings.append(finding("INCIDENT_UNTRACED", f"{incident_id} identifies no change request or finding", node=incident_id))
        for change_id in change_requests:
            if not any(source == change_id for source, _ in evaluates_change_to):
                findings.append(finding("CHANGE_REQUEST_UNTRACED", f"{change_id} does not evaluate a change to a requirement or artifact", node=change_id))
        return findings

    return findings


def trace_stage_status(graph: dict, stage: str) -> dict:
    findings = trace_graph_findings(graph, stage)
    return {
        "stage": stage,
        "status": findings_status(findings),
        "errors": sum(1 for item in findings if item["severity"] == "error"),
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Workflow status projection (schemas/WORKFLOW_STATUS.schema.json)
# ---------------------------------------------------------------------------

STATUS_STAGES = ("classify", *CANONICAL_STAGES, "closed")
STATUS_REASON_CODES = BLOCKING_REASON_CODES | {"UNKNOWN"}

# Statuses that claim the task may proceed. They may not carry a blocking
# reason, the reason UNKNOWN or a non-empty ``unknowns`` list.
READY_STATUSES = frozenset({"baseline_frozen", "ready_to_build", "release_ready", "operating", "closed"})
# Statuses that only make sense with at least one reason code.
REASON_REQUIRED_STATUSES = frozenset({"blocked", "evidence_stale", "findings_unresolved", "gate_1_pending", "gate_2_pending"})
# Pending is not passing: an open observation window or a missing signal
# reading is reported as in_progress (still observing) or blocked.
OBSERVATION_PENDING_STATUSES = frozenset({"in_progress", "blocked"})
# A projection that is not produced by a runtime cannot claim a boundary that
# only an enforcing host or runtime can provide.
UNVERIFIED_PROJECTION_SOURCES = frozenset({"manual", "unknown"})
RUNTIME_ONLY_ENFORCEMENT_MODES = frozenset({"local_guard", "runtime_checked", "isolated_execution", "protected_effect"})

_ANY_OPEN_STAGE = frozenset({"in_progress", "blocked", "needs_classification"})
# Allowed status per stage (D4 stage vocabulary). in_progress, blocked and
# needs_classification (mid-flight escalation) are allowed in every open stage.
STAGE_STATUSES: dict[str, frozenset] = {
    "classify": frozenset({"not_initialized", "needs_classification", "in_progress", "blocked"}),
    "specify": frozenset({"draft_needed", "findings_unresolved", "gate_1_pending", "baseline_frozen"}) | _ANY_OPEN_STAGE,
    "plan": frozenset({"baseline_frozen", "plan_pending", "findings_unresolved", "ready_to_build"}) | _ANY_OPEN_STAGE,
    "build": frozenset({"ready_to_build", "evidence_stale"}) | _ANY_OPEN_STAGE,
    "prove": frozenset({"verification_pending", "findings_unresolved", "evidence_stale", "gate_2_pending", "release_ready"}) | _ANY_OPEN_STAGE,
    "release": frozenset({"gate_2_pending", "evidence_stale", "release_ready"}) | _ANY_OPEN_STAGE,
    "operate": frozenset({"operating", "evidence_stale", "evolve_due"}) | _ANY_OPEN_STAGE,
    "evolve": frozenset({"evolve_due", "closed"}) | _ANY_OPEN_STAGE,
    "closed": frozenset({"closed"}),
}

# Finding code -> WORKFLOW_STATUS reason code, per record kind. Every error
# finding maps: codes without an explicit entry fall back to the kind default.
# Warnings map only when listed here (a pending reading is not passing).
FINDING_REASON_CODES: dict[str, dict[str, str]] = {
    "requirements": {
        "SCOPE_MISSING": "MISSING_SCOPE",
        "SCOPE_OBJECTIVE_MISSING": "MISSING_SCOPE",
        "SCOPE_IN_SCOPE_MISSING": "MISSING_SCOPE",
        "SCOPE_NON_GOALS_MISSING": "MISSING_NON_GOALS",
        "BASELINE_REFERENCE_MISSING": "BASELINE_MISSING",
    },
    "plan": {
        "TASK_CYCLE": "TASK_CYCLE",
        "SELF_DEPENDENCY": "TASK_CYCLE",
        "WRITE_SCOPE_OVERLAP": "WRITE_SCOPE_OVERLAP",
        "RESOURCE_CONFLICT": "WRITE_SCOPE_OVERLAP",
        "DEPENDENCY_MISSING": "DEPENDENCY_MISSING",
        "REQUIREMENT_LINEAGE_MISSING": "TRACE_GAP",
    },
    "dod": {
        "TEST_ZERO": "TEST_ZERO",
        "THRESHOLD_NOT_APPLIED": "THRESHOLD_NOT_APPLIED",
        "SUBJECT_CHANGED": "SUBJECT_CHANGED",
        "STALE_RESULT": "EVIDENCE_STALE",
        "FALSE_GREEN": "EVIDENCE_CONTRADICTORY",
        "CHECK_FAILED": "FINDINGS_UNRESOLVED",
        "THRESHOLD_FAILED": "FINDINGS_UNRESOLVED",
    },
    "trace": {
        "BASELINE_MISSING": "BASELINE_MISSING",
        "REQUIREMENT_STILL_DRAFT": "GATE_1_PENDING",
        "ORPHAN_ARTIFACT": "ORPHAN_ARTIFACT",
        "ORPHAN_TEST": "ORPHAN_ARTIFACT",
        "EVIDENCE_MISSING": "EVIDENCE_MISSING",
        "ARTIFACT_EVIDENCE_MISSING": "EVIDENCE_MISSING",
        "RELEASE_NODE_MISSING": "RELEASE_PAYLOAD_INCOMPLETE",
        "RELEASE_PAYLOAD_INCOMPLETE": "RELEASE_PAYLOAD_INCOMPLETE",
        "RELEASE_SIGNAL_MISSING": "SIGNAL_MISSING",
        "OBSERVATION_MISSING": "SIGNAL_MISSING",
        "SIGNAL_READING_PENDING": "OBSERVATION_PENDING",
        "INCIDENT_UNTRACED": "INCIDENT_UNTRACED",
    },
    "operational": {
        "OPERATIONAL_PCB_AUTHORIZATION": "AUTHORITY_UNVERIFIED",
        "OPERATIONAL_PCB_AUTH_REF": "AUTHORITY_UNVERIFIED",
    },
    "cycle_review": {
        "CYCLE_CONTROL_CHANGE_APPROVAL": "AUTHORITY_UNVERIFIED",
        "CYCLE_OBSERVATION_PENDING": "OBSERVATION_PENDING",
    },
}
STATUS_REASON_DEFAULTS: dict[str, str] = {
    "requirements": "FINDINGS_UNRESOLVED",
    "plan": "PLAN_PENDING",
    "dod": "EVIDENCE_MISSING",
    "trace": "TRACE_GAP",
    "operational": "FINDINGS_UNRESOLVED",
    "cycle_review": "CYCLE_REVIEW_DUE",
}


def status_reason_codes(kind: str, findings: Iterable[dict]) -> list[str]:
    """Project record findings onto WORKFLOW_STATUS reason codes."""
    explicit = FINDING_REASON_CODES.get(kind, {})
    default = STATUS_REASON_DEFAULTS.get(kind, "FINDINGS_UNRESOLVED")
    reasons: set[str] = set()
    for item in findings:
        code = item.get("code")
        if code in explicit:
            reasons.add(explicit[code])
        elif item.get("severity") == "error":
            reasons.add(default)
    return sorted(reasons)


def _string_member(value: Any, allowed: Iterable[str]) -> bool:
    return isinstance(value, str) and value in allowed


def workflow_status_findings(instance: dict) -> list[dict]:
    findings: list[dict] = []
    if not isinstance(instance, dict):
        return [finding("STATUS_TYPE", "workflow status must be an object")]
    if instance.get("schema_version") != "1.0":
        findings.append(finding("STATUS_SCHEMA_VERSION", "workflow status schema_version must be '1.0'", path="schema_version"))
    if not _string_member(instance.get("risk_level"), RISK_ORDER):
        findings.append(finding("STATUS_RISK_INVALID", "risk_level must be L0-L4", path="risk_level"))
    stage = instance.get("stage")
    status = instance.get("status")
    if not _string_member(stage, STATUS_STAGES):
        findings.append(finding("STATUS_STAGE_INVALID", f"invalid stage {stage!r}", path="stage"))
        stage = None
    if not _string_member(status, WORKFLOW_STATUSES):
        findings.append(finding("STATUS_VALUE_INVALID", f"invalid status {status!r}", path="status"))
        status = None
    if stage is not None and status is not None and status not in STAGE_STATUSES[stage]:
        findings.append(finding(
            "STATUS_STAGE_MISMATCH",
            f"status {status} is not a valid status for stage {stage}; allowed: {sorted(STAGE_STATUSES[stage])}",
            path="status",
        ))
    raw_reasons = instance.get("reason_codes", [])
    if not isinstance(raw_reasons, list):
        findings.append(finding("STATUS_REASONS_TYPE", "reason_codes must be an array", path="reason_codes"))
        raw_reasons = []
    reasons: list[str] = []
    for index, reason in enumerate(raw_reasons):
        if _string_member(reason, STATUS_REASON_CODES):
            reasons.append(reason)
        else:
            findings.append(finding("STATUS_REASON_INVALID", f"unknown reason code {reason!r}", path=f"reason_codes[{index}]"))
    unknowns = instance.get("unknowns", [])
    if unknowns is None:
        unknowns = []
    if not isinstance(unknowns, list):
        findings.append(finding("STATUS_UNKNOWNS_TYPE", "unknowns must be an array", path="unknowns"))
        unknowns = [unknowns]
    if instance.get("authority_granted") is not False:
        findings.append(finding("STATUS_AUTHORITY_GRANT", "a status projection may not grant authority; authority_granted must be present and false", path="authority_granted"))
    if not _string_member(instance.get("enforcement_mode"), ENFORCEMENT_MODES):
        findings.append(finding("STATUS_ENFORCEMENT_INVALID", "unknown enforcement_mode", path="enforcement_mode"))
    if status in REASON_REQUIRED_STATUSES and not raw_reasons:
        findings.append(finding("STATUS_REASON_MISSING", f"{status} requires at least one reason code", path="reason_codes"))
    if status in READY_STATUSES:
        # UNKNOWN and a non-empty unknowns list block a ready status exactly
        # like a blocking reason: unknown is not passing.
        blockers = sorted(set(reasons) & (BLOCKING_REASON_CODES | {"UNKNOWN"}))
        if blockers:
            findings.append(finding("STATUS_READY_WITH_BLOCKER", f"{status} cannot be reported with blocking reasons {blockers}", path="reason_codes"))
        elif unknowns:
            findings.append(finding(
                "STATUS_READY_WITH_BLOCKER",
                f"{status} cannot be reported while unknowns remain; unknown is not passing",
                path="unknowns",
            ))
    if "OBSERVATION_PENDING" in reasons and status is not None and status not in OBSERVATION_PENDING_STATUSES:
        findings.append(finding(
            "STATUS_OBSERVATION_PENDING_MISREPORTED",
            f"a pending observation is reported as in_progress or blocked, not as {status}; pending is not passing",
            path="status",
        ))
    steps = instance.get("next_steps", [])
    if not isinstance(steps, list):
        findings.append(finding("STATUS_STEPS_TYPE", "next_steps must be an array", path="next_steps"))
    elif len(steps) > 3:
        findings.append(finding("STATUS_TOO_MANY_STEPS", "next_steps must contain three or fewer actionable steps", path="next_steps"))
    elif status != "closed" and not steps:
        findings.append(finding("STATUS_STEPS_MISSING", "an open status requires at least one next step", path="next_steps"))
    if status != "closed" and not _non_empty_string(instance.get("next_action")):
        findings.append(finding("STATUS_NEXT_ACTION_MISSING", "next_action is required until the task is closed", path="next_action"))
    if "UNKNOWN" in reasons and not unknowns:
        findings.append(finding("STATUS_UNKNOWN_UNDECLARED", "reason UNKNOWN requires an unknowns list", path="unknowns"))
    if (
        _string_member(instance.get("projection_source"), UNVERIFIED_PROJECTION_SOURCES)
        and _string_member(instance.get("enforcement_mode"), RUNTIME_ONLY_ENFORCEMENT_MODES)
    ):
        findings.append(finding(
            "STATUS_MANUAL_ENFORCEMENT_OVERCLAIM",
            f"a {instance['projection_source']} projection cannot claim {instance['enforcement_mode']} enforcement",
            path="enforcement_mode",
        ))
    return findings


# ---------------------------------------------------------------------------
# Operational acceptance (schemas/OPERATIONAL_ACCEPTANCE.schema.json)
# ---------------------------------------------------------------------------

def _required_strings(instance: dict, fields: Iterable[str], prefix: str = "") -> list[dict]:
    findings: list[dict] = []
    for field in fields:
        value = instance.get(field)
        if not _non_empty_string(value):
            findings.append(finding("OPERATIONAL_FIELD_MISSING", f"{prefix}{field} is required", path=f"{prefix}{field}"))
    return findings


def _operational_threshold_findings(instance: dict) -> list[dict]:
    findings: list[dict] = []
    threshold = instance.get("threshold")
    if not isinstance(threshold, dict):
        return [finding("OPERATIONAL_THRESHOLD_MISSING", "threshold object is required", path="threshold")]
    if not _string_member(threshold.get("operator"), ("ge", "gt", "le", "lt", "eq", "neq")):
        findings.append(finding("OPERATIONAL_THRESHOLD_OPERATOR", "threshold.operator must be ge/gt/le/lt/eq/neq", path="threshold.operator"))
    if not isinstance(threshold.get("value"), (int, float)) or isinstance(threshold.get("value"), bool):
        findings.append(finding("OPERATIONAL_THRESHOLD_VALUE", "threshold.value must be numeric", path="threshold.value"))
    if not isinstance(threshold.get("window"), str) or not DURATION_RE.fullmatch(threshold.get("window", "")):
        findings.append(finding("OPERATIONAL_THRESHOLD_WINDOW", "threshold.window must be a duration such as 15m or 24h", path="threshold.window"))
    return findings


# Stages at which an operational acceptance record is a plan drafted with the
# requirement revision (before Gate 1) or confirmed during plan/build/prove.
# Artifact identity and fabrication authorization do not exist yet at these
# stages; they are required once the record is used for release (``stage``
# release/operate, or no ``stage`` declared).
OPERATIONAL_DRAFT_STAGES = ("specify", "plan", "build", "prove")
OPERATIONAL_RECORD_STAGES = (*OPERATIONAL_DRAFT_STAGES, "release", "operate")


def operational_acceptance_findings(instance: dict) -> list[dict]:
    findings: list[dict] = []
    if not isinstance(instance, dict):
        return [finding("OPERATIONAL_TYPE", "operational acceptance record must be an object")]
    if instance.get("schema_version") != "1.0":
        findings.append(finding("OPERATIONAL_SCHEMA_VERSION", "operational acceptance schema_version must be '1.0'", path="schema_version"))
    findings += _required_strings(instance, ("requirement_ref", "owner_role"))
    ref = instance.get("requirement_ref")
    if isinstance(ref, str) and not REQUIREMENT_REF_RE.fullmatch(ref):
        findings.append(finding("OPERATIONAL_REQUIREMENT_REF", "requirement_ref must be REQ-XXXX@revision", path="requirement_ref"))
    record_stage = instance.get("stage")
    if record_stage is not None and not _string_member(record_stage, OPERATIONAL_RECORD_STAGES):
        findings.append(finding("OPERATIONAL_STAGE_INVALID", f"stage must be one of {list(OPERATIONAL_RECORD_STAGES)}", path="stage"))
        record_stage = None
    at_release = record_stage not in OPERATIONAL_DRAFT_STAGES
    kind = instance.get("artifact_kind")
    if not _string_member(kind, ("software_service", "library", "firmware", "pcb")):
        findings.append(finding("OPERATIONAL_ARTIFACT_KIND", "artifact_kind must be software_service, library, firmware or pcb", path="artifact_kind"))
        return findings
    if kind in {"software_service", "firmware"}:
        findings += _operational_threshold_findings(instance)
        if not isinstance(instance.get("observation_window"), str) or not DURATION_RE.fullmatch(instance.get("observation_window", "")):
            findings.append(finding("OPERATIONAL_OBSERVATION_WINDOW", "observation_window must be a duration", path="observation_window"))
    elif instance.get("threshold") is not None:
        findings += _operational_threshold_findings(instance)
        if instance.get("observation_window") is not None and (
            not isinstance(instance.get("observation_window"), str)
            or not DURATION_RE.fullmatch(instance.get("observation_window", ""))
        ):
            findings.append(finding("OPERATIONAL_OBSERVATION_WINDOW", "observation_window must be a duration", path="observation_window"))
    if kind == "software_service":
        findings += _required_strings(instance, ("signal", "measurement_ref", "rollout_policy_ref", "rollback_plan_ref", "rollback_verification_ref"))
    elif kind == "library":
        findings += _required_strings(instance, ("publication_integrity", "install_compatibility", "deprecation_recovery"))
        if instance.get("signal") and instance.get("measurement_ref"):
            findings.append(finding(
                "OPERATIONAL_LIBRARY_CANARY",
                "a library has no runtime canary; use publication integrity, install/compatibility and consumer feedback",
                severity="warning",
                path="signal",
            ))
    elif kind == "firmware":
        findings += _required_strings(instance, (
            "signal", "measurement_ref", "observed_behavior", "board_revision",
            "bootloader_revision", "target_hardware", "recovery_path", "bench_or_hil_ref",
            "rollback_plan_ref", "rollback_verification_ref",
        ))
        if (at_release or instance.get("image_digest") is not None) and not _is_digest(instance.get("image_digest")):
            findings.append(finding("OPERATIONAL_IMAGE_DIGEST", "firmware image_digest must be a full sha256 digest", path="image_digest"))
    elif kind == "pcb":
        findings += _required_strings(instance, ("revision", "bom_ref", "fabrication_scope", "receiving_inspection", "bring_up_plan", "containment_plan"))
        if (at_release or instance.get("archive_digest") is not None) and not _is_digest(instance.get("archive_digest")):
            findings.append(finding("OPERATIONAL_ARCHIVE_DIGEST", "PCB archive_digest must be a full sha256 digest", path="archive_digest"))
        authorized = instance.get("fabrication_authorized")
        if authorized is not None and not isinstance(authorized, bool):
            findings.append(finding("OPERATIONAL_PCB_AUTHORIZATION", "fabrication_authorized must be a boolean", path="fabrication_authorized"))
        elif at_release and authorized is not True:
            findings.append(finding(
                "OPERATIONAL_PCB_AUTHORIZATION",
                "PCB fabrication at release requires explicit human authorization (fabrication_authorized: true)",
                path="fabrication_authorized",
            ))
        if (at_release or authorized is True) and not _non_empty_string(instance.get("fabrication_authorization_ref")):
            findings.append(finding("OPERATIONAL_PCB_AUTH_REF", "fabrication_authorization_ref is required when fabrication is authorized or the record is used for release", path="fabrication_authorization_ref"))
    if instance.get("synthetic") is True and not _non_empty_string(instance.get("synthetic_label")):
        findings.append(finding("OPERATIONAL_SYNTHETIC_LABEL", "synthetic readings must be explicitly labelled", path="synthetic_label"))
    return findings


# ---------------------------------------------------------------------------
# Cycle review / Evolve (schemas/CYCLE_REVIEW.schema.json)
# ---------------------------------------------------------------------------

def cycle_review_findings(instance: dict, *, current_baseline_ref: str | None = None) -> list[dict]:
    """Check a cycle review.

    The same-baseline guard compares every control-changing improvement's
    ``effective_baseline_ref`` with the review's own ``baseline_ref`` (the
    baseline under review) and with ``current_baseline_ref`` supplied by a
    trusted caller. A control change without ``effective_baseline_ref`` is
    rejected: an unnamed target baseline cannot be shown to be a future one.
    """
    findings: list[dict] = []
    if not isinstance(instance, dict):
        return [finding("CYCLE_TYPE", "cycle review must be an object")]
    if instance.get("schema_version") != "1.0":
        findings.append(finding("CYCLE_SCHEMA_VERSION", "cycle review schema_version must be '1.0'", path="schema_version"))
    for field in ("cycle_id", "task_id", "review_date", "review_kind"):
        if not _non_empty_string(instance.get(field)):
            findings.append(finding("CYCLE_FIELD_MISSING", f"{field} is required", path=field))
    reviewed_baseline = instance.get("baseline_ref")
    if reviewed_baseline is not None and not _non_empty_string(reviewed_baseline):
        findings.append(finding("CYCLE_BASELINE_REF_INVALID", "baseline_ref must be a non-empty baseline reference when present", path="baseline_ref"))
        reviewed_baseline = None
    guarded_baselines = {
        ref for ref in (reviewed_baseline, current_baseline_ref) if _non_empty_string(ref)
    }
    if not _string_member(instance.get("review_kind"), ("release", "merge", "batch", "incident")):
        findings.append(finding("CYCLE_REVIEW_KIND", "review_kind must be release, merge, batch or incident", path="review_kind"))
    if instance.get("review_kind") == "release" and not _non_empty_string(instance.get("release_ref")):
        findings.append(finding("CYCLE_RELEASE_REF", "release reviews require release_ref", path="release_ref"))
    if instance.get("observation_window_closed") is not True:
        findings.append(finding(
            "CYCLE_OBSERVATION_PENDING",
            "the observation window is still open; record the review as pending, not closed",
            severity="warning",
            path="observation_window_closed",
        ))
    metrics = instance.get("metrics", [])
    if not isinstance(metrics, list):
        findings.append(finding("CYCLE_METRICS_TYPE", "metrics must be an array", path="metrics"))
        metrics = []
    for index, metric in enumerate(metrics):
        path = f"metrics[{index}]"
        if not isinstance(metric, dict) or not _non_empty_string(metric.get("name")):
            findings.append(finding("CYCLE_METRIC_NAME", "metric.name is required", path=f"{path}.name"))
            continue
        if not _non_empty_string(metric.get("denominator")):
            findings.append(finding("CYCLE_METRIC_DENOMINATOR", f"{metric['name']}: denominator must be explicit", path=f"{path}.denominator"))
        value = metric.get("value")
        if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool)):
            findings.append(finding("CYCLE_METRIC_VALUE_TYPE", f"{metric['name']}: value must be a number or null", path=f"{path}.value"))
        if value is None and metric.get("missing_data") is not True:
            findings.append(finding("CYCLE_METRIC_MISSING", f"{metric['name']}: missing values must be declared, not treated as zero", path=f"{path}.value"))
        if metric.get("missing_data") is True and value is not None:
            findings.append(finding("CYCLE_METRIC_VALUE_WITH_MISSING_DATA", f"{metric['name']}: a metric declared missing_data must have value null", path=f"{path}.value"))
        if metric.get("missing_data") is True and not _non_empty_string(metric.get("missing_reason")):
            findings.append(finding("CYCLE_METRIC_REASON", f"{metric['name']}: missing_data requires a reason", path=f"{path}.missing_reason"))
    improvements = instance.get("improvements", [])
    no_improvement = instance.get("no_material_improvement")
    if not isinstance(improvements, list):
        findings.append(finding("CYCLE_IMPROVEMENTS_TYPE", "improvements must be an array", path="improvements"))
        improvements = []
    if not improvements:
        if not isinstance(no_improvement, dict) or no_improvement.get("proposed") is not False or not _non_empty_string(no_improvement.get("rationale")):
            findings.append(finding(
                "CYCLE_IMPROVEMENT_OR_RATIONALE",
                "record at least one improvement, or explicitly state that no material improvement is proposed with a rationale",
                path="no_material_improvement",
            ))
    seen: set[str] = set()
    for index, improvement in enumerate(improvements):
        path = f"improvements[{index}]"
        if not isinstance(improvement, dict):
            findings.append(finding("CYCLE_IMPROVEMENT_TYPE", "improvement must be an object", path=path))
            continue
        improvement_id = improvement.get("id")
        if not _non_empty_string(improvement_id) or not re.fullmatch(r"IMP-[A-Z0-9-]+", str(improvement_id)):
            findings.append(finding("CYCLE_IMPROVEMENT_ID", f"invalid improvement id {improvement_id!r}", path=f"{path}.id"))
        elif improvement_id in seen:
            findings.append(finding("CYCLE_IMPROVEMENT_DUPLICATE", f"duplicate improvement {improvement_id}", path=f"{path}.id"))
        else:
            seen.add(improvement_id)
        for field in ("owner_role", "due_date", "evidence_refs"):
            value = improvement.get(field)
            if field == "evidence_refs":
                if not isinstance(value, list) or not value:
                    findings.append(finding("CYCLE_IMPROVEMENT_EVIDENCE", f"{improvement_id}: evidence_refs must be non-empty", path=f"{path}.{field}"))
            elif not _non_empty_string(value):
                findings.append(finding("CYCLE_IMPROVEMENT_FIELD", f"{improvement_id}: {field} is required", path=f"{path}.{field}"))
        if improvement.get("changes_controls") is True:
            if not _non_empty_string(improvement.get("governance_conversion_ref")):
                findings.append(finding("CYCLE_CONTROL_CHANGE_UNTRACED", f"{improvement_id}: control changes require a governance_conversion_ref", path=f"{path}.governance_conversion_ref"))
            if improvement.get("effective_for_future_baseline") is not True:
                findings.append(finding("CYCLE_CONTROL_CHANGE_CURRENT", f"{improvement_id}: a control change may only take effect in a future baseline", path=f"{path}.effective_for_future_baseline"))
            if not _non_empty_string(improvement.get("independent_approval_ref")):
                findings.append(finding("CYCLE_CONTROL_CHANGE_APPROVAL", f"{improvement_id}: control changes require an independent approval reference", path=f"{path}.independent_approval_ref"))
            effective_baseline = improvement.get("effective_baseline_ref")
            if not _non_empty_string(effective_baseline):
                findings.append(finding(
                    "CYCLE_CONTROL_CHANGE_BASELINE_MISSING",
                    f"{improvement_id}: a control change must name the future baseline it takes effect in (effective_baseline_ref)",
                    path=f"{path}.effective_baseline_ref",
                ))
            elif effective_baseline in guarded_baselines:
                findings.append(finding("SAME_TASK_CONTROL_CHANGE", f"{improvement_id}: cannot change the controls of the baseline under review", path=f"{path}.effective_baseline_ref"))
        if improvement.get("status") == "validated" and not improvement.get("effectiveness_evidence"):
            findings.append(finding("CYCLE_EFFECTIVENESS_MISSING", f"{improvement_id}: validated status requires effectiveness evidence", path=f"{path}.effectiveness_evidence"))
        if not _string_member(improvement.get("status"), ("proposed", "approved", "deployed", "validated", "rejected")):
            findings.append(finding("CYCLE_IMPROVEMENT_STATUS", f"{improvement_id}: invalid status", path=f"{path}.status"))
    return findings


# ---------------------------------------------------------------------------
# Workflow profiles (profiles/workflows/*.yaml)
# ---------------------------------------------------------------------------

def workflow_profile_findings(profile: dict, skills: dict[str, dict], *, packaging_profiles: dict[str, dict] | None = None) -> list[dict]:
    """Check route closure of a workflow profile over the skill catalog.

    Every referenced skill (always_load, stages, conditional, preview_skills,
    domain_build) must exist, may be a draft only with an explicit preview
    approval, and must have its routing prerequisites referenced. The stable
    packaging profile must install the always-loaded, stage and preview
    skills. Conditional and domain build skills are deliberately not part of
    package closure: conditional skills may come from another package, and the
    user installs the one domain build skill that matches the repository.
    """
    findings: list[dict] = []
    if not isinstance(profile, dict):
        return [finding("PROFILE_TYPE", "workflow profile must be an object")]
    if profile.get("schema_version") != "1.0":
        findings.append(finding("PROFILE_SCHEMA_VERSION", "workflow profile schema_version must be '1.0'", path="schema_version"))
    for field in ("profile", "version", "description"):
        if not _non_empty_string(profile.get(field)):
            findings.append(finding("PROFILE_FIELD_MISSING", f"{field} is required", path=field))
    always = profile.get("always_load", [])
    if not isinstance(always, list):
        always = []
    if any(not isinstance(item, str) for item in always):
        findings.append(finding("PROFILE_SKILL_TYPE", "always_load contains a non-string entry", path="always_load"))
    always = [item for item in always if isinstance(item, str)]
    if "agile-v-core" not in always:
        findings.append(finding("PROFILE_CORE_MISSING", "always_load must include agile-v-core", path="always_load"))
    stages = profile.get("stages")
    if not isinstance(stages, dict):
        return findings + [finding("PROFILE_STAGES_MISSING", "stages must be an object", path="stages")]
    stage_names = {str(name) for name in stages}
    if stage_names != set(CANONICAL_STAGES) or len(stage_names) != len(stages):
        findings.append(finding(
            "PROFILE_STAGES_INCOMPLETE",
            f"stages must be exactly {CANONICAL_STAGES}; missing={sorted(set(CANONICAL_STAGES) - stage_names)}, extra={sorted(stage_names - set(CANONICAL_STAGES))}",
            path="stages",
        ))
    referenced: set[str] = set(always)
    stage_skills: set[str] = set()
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
            stage_skills.add(skill)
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
    approved_preview: set[str] = set()
    if preview:
        if not isinstance(preview, list):
            findings.append(finding("PROFILE_PREVIEW_TYPE", "preview_skills must be an array", path="preview_skills"))
            preview = []
        for entry in preview:
            if not isinstance(entry, dict) or not _non_empty_string(entry.get("skill")) or entry.get("approval_required") is not True:
                findings.append(finding("PROFILE_PREVIEW_APPROVAL", "preview skills require an explicit approval_required: true entry", path="preview_skills"))
                continue
            referenced.add(entry["skill"])
            approved_preview.add(entry["skill"])

    def draft_unapproved(skill: str) -> bool:
        return skills[skill].get("status") == "draft" and skill not in approved_preview

    for skill in sorted(referenced):
        if skill not in skills:
            findings.append(finding("PROFILE_UNKNOWN_SKILL", f"unknown skill {skill}", skill=skill))
            continue
        entry = skills[skill]
        if draft_unapproved(skill):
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
                if not isinstance(skill, str):
                    findings.append(finding("PROFILE_DOMAIN_TYPE", "domain_build entries must be skill names", path="domain_build"))
                elif skill not in skills:
                    findings.append(finding("PROFILE_UNKNOWN_DOMAIN", f"unknown domain build skill {skill}", skill=skill))
                elif not str(skills[skill].get("path", "")).startswith("domains/"):
                    findings.append(finding("PROFILE_DOMAIN_PATH", f"{skill} is not a domain build skill", skill=skill))
                else:
                    if draft_unapproved(skill):
                        findings.append(finding("PROFILE_DRAFT_SKILL", f"draft domain build skill {skill} is referenced without explicit preview approval", skill=skill))
                    for prerequisite in skills[skill].get("routing", {}).get("prerequisites", []):
                        if prerequisite not in referenced:
                            findings.append(finding(
                                "PROFILE_PREREQUISITE_MISSING",
                                f"domain build skill {skill} requires {prerequisite}, which the profile does not reference",
                                skill=skill,
                            ))
    package = profile.get("packaging_profile")
    if package is not None:
        if not isinstance(package, str) or packaging_profiles is None or package not in packaging_profiles:
            findings.append(finding("PROFILE_PACKAGE_MISSING", f"packaging profile {package!r} does not exist", path="packaging_profile"))
        elif packaging_profiles[package].get("channel") != "stable":
            findings.append(finding("PROFILE_PACKAGE_CHANNEL", f"packaging profile {package!r} is not stable", path="packaging_profile"))
        else:
            # Conditional skills are selected by risk/domain and may be
            # supplied by a separate package (for example the regulated
            # profile). The stable package must close over the always-loaded
            # and stage skills; it does not have to install every optional
            # high-assurance adapter. Domain build skills are added by the
            # user for the repository's language and are not required here.
            packaged_required = set(always) | stage_skills | approved_preview
            include = packaging_profiles[package].get("include", [])
            packaged = {item for item in include if isinstance(item, str)} if isinstance(include, list) else set()
            missing = packaged_required - packaged
            if missing:
                findings.append(finding("PROFILE_PACKAGE_CLOSURE", f"packaging profile {package!r} does not include {sorted(missing)}", path="packaging_profile"))
    return findings


# ---------------------------------------------------------------------------
# Extension manifests (extensions/manifest.schema.json)
# ---------------------------------------------------------------------------

EXTENSION_KINDS = {"evidence_profile", "review_lens", "dod_check", "domain_profile", "template", "router_metadata"}
EXTENSION_DOMAINS = ("generic", "software", "firmware", "pcb")
# An extension is declarative: it never executes on load and grants no
# permission, so it cannot itself be a runtime, isolation or protected-effect
# boundary. It may claim advisory, prompt_only or local_guard (a host hook that
# consumes it); the stronger claims belong to a conforming runtime.
EXTENSION_OVERCLAIM_MODES = frozenset({"runtime_checked", "isolated_execution", "protected_effect"})
# interface_range: one or more space-separated comparators, e.g. ">=1.0 <2.0".
INTERFACE_RANGE_RE = re.compile(r"^(?:>=|<=|>|<|==|=)?\d+(?:\.\d+){0,2}(?: +(?:>=|<=|>|<|==|=)?\d+(?:\.\d+){0,2})*$")


def extension_manifest_findings(manifest: dict, *, skills: dict[str, dict], file_exists=None, file_digest=None, test_exists=None) -> list[dict]:
    """Validate an extension without importing or executing it.

    ``file_exists``, ``file_digest`` and ``test_exists`` are injected callables
    so this module stays free of filesystem policy; ``tools/check_extensions.py``
    supplies path-confined implementations. ``test_exists(reference)`` receives
    each ``tests`` entry (``path`` or ``path::test_name``) and returns whether it
    resolves.
    """
    findings: list[dict] = []
    if not isinstance(manifest, dict):
        return [finding("EXT_TYPE", "extension manifest must be an object")]
    if manifest.get("schema_version") != "1.0":
        findings.append(finding("EXT_SCHEMA_VERSION", "extension schema_version must be '1.0'", path="schema_version"))
    ext = manifest.get("extension", manifest)
    if not isinstance(ext, dict):
        return findings + [finding("EXT_TYPE", "extension must be an object", path="extension")]
    for field in ("id", "version", "kind", "interface_range", "entry_path", "owner"):
        if not _non_empty_string(ext.get(field)):
            findings.append(finding("EXT_FIELD_MISSING", f"{field} is required", path=f"extension.{field}"))
    interface_range = ext.get("interface_range")
    if _non_empty_string(interface_range) and not INTERFACE_RANGE_RE.fullmatch(interface_range.strip()):
        findings.append(finding(
            "EXT_INTERFACE_RANGE_INVALID",
            f"interface_range {interface_range!r} must be space-separated comparators such as '>=1.0 <2.0'",
            path="extension.interface_range",
        ))
    activation = ext.get("activation")
    if not isinstance(activation, dict) or not _non_empty_string(activation.get("condition")):
        findings.append(finding("EXT_ACTIVATION_MISSING", "activation.condition is required", path="extension.activation.condition"))
    elif not _non_empty_string(activation.get("trusted_config_ref")):
        findings.append(finding(
            "EXT_ACTIVATION_TRUST",
            "activation must name trusted configuration outside candidate write authority",
            path="extension.activation.trusted_config_ref",
        ))
    if not _string_member(ext.get("kind"), EXTENSION_KINDS):
        findings.append(finding("EXT_KIND_INVALID", f"unknown extension kind {ext.get('kind')!r}", path="extension.kind"))
    claim = ext.get("enforcement_claim")
    if not _string_member(claim, ENFORCEMENT_MODES):
        findings.append(finding("EXT_ENFORCEMENT_INVALID", f"enforcement_claim must be one of {list(ENFORCEMENT_MODES)}", path="extension.enforcement_claim"))
    elif claim in EXTENSION_OVERCLAIM_MODES:
        findings.append(finding(
            "EXT_ENFORCEMENT_OVERCLAIM",
            f"a declarative extension cannot claim {claim} enforcement; only a conforming runtime can",
            path="extension.enforcement_claim",
        ))
    entry = ext.get("entry_path")
    if isinstance(entry, str):
        normalized = posixpath.normpath(entry)
        if normalized.startswith("../") or normalized.startswith("/") or "\\" in entry or normalized in {".", ".."}:
            findings.append(finding("EXT_PATH_ESCAPE", "entry_path must stay inside the extension directory", path="extension.entry_path"))
        elif file_exists is not None and not file_exists(normalized):
            findings.append(finding("EXT_ENTRY_MISSING", f"entry_path {entry!r} does not exist", path="extension.entry_path"))
        else:
            declared = ext.get("digest")
            if not _is_digest(declared):
                findings.append(finding("EXT_DIGEST_INVALID", "digest must be a full sha256 digest", path="extension.digest"))
            elif file_digest is not None and file_digest(normalized) != declared:
                findings.append(finding("EXT_DIGEST_MISMATCH", "declared digest does not match the entry file", path="extension.digest"))
    provides = ext.get("provides", [])
    requires = ext.get("requires", [])
    for field, values in (("provides", provides), ("requires", requires)):
        if not isinstance(values, list):
            findings.append(finding("EXT_CAPABILITY_TYPE", f"{field} must be an array", path=f"extension.{field}"))
            continue
        for capability in values:
            if not isinstance(capability, str) or not re.fullmatch(r"org\.agile-v(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)+", capability):
                findings.append(finding("EXT_CAPABILITY_INVALID", f"invalid capability {capability!r}", path=f"extension.{field}"))
    if isinstance(requires, list):
        provided = {
            capability
            for entry in skills.values()
            for capability in entry.get("capabilities", {}).get("provides", [])
        }
        for capability in requires:
            if isinstance(capability, str) and capability not in provided:
                findings.append(finding(
                    "EXT_REQUIRES_UNKNOWN",
                    f"required capability {capability!r} is not provided by any catalog skill",
                    severity="warning",
                    path="extension.requires",
                ))
    if ext.get("grants_permissions") is True:
        findings.append(finding("EXT_PERMISSION_INCREASE", "an extension may not grant permissions", path="extension.grants_permissions"))
    if ext.get("weaken_core_controls") is True:
        findings.append(finding("EXT_WEAKENS_CONTROLS", "an extension may not weaken mandatory controls", path="extension.weaken_core_controls"))
    if ext.get("executes_on_load") is True:
        findings.append(finding("EXT_AUTO_EXECUTION", "an extension may not execute code on load", path="extension.executes_on_load"))
    supported = ext.get("supported_risk_levels", [])
    if not isinstance(supported, list) or not supported or any(not _string_member(level, RISK_ORDER) for level in supported):
        findings.append(finding("EXT_RISK_INVALID", "supported_risk_levels must be a non-empty subset of L0-L4", path="extension.supported_risk_levels"))
    domains = ext.get("supported_domains")
    if domains is not None:
        if not isinstance(domains, list) or any(not _string_member(item, EXTENSION_DOMAINS) for item in domains):
            findings.append(finding("EXT_DOMAIN_INVALID", "supported_domains must be a subset of generic/software/firmware/pcb", path="extension.supported_domains"))
    tests = ext.get("tests", [])
    if not isinstance(tests, list) or not tests:
        findings.append(finding("EXT_TESTS_MISSING", "extensions require test references", path="extension.tests"))
    else:
        for index, reference in enumerate(tests):
            if not _non_empty_string(reference):
                findings.append(finding("EXT_TESTS_MISSING", "test references must be non-empty strings", path=f"extension.tests[{index}]"))
            elif test_exists is not None and not test_exists(reference):
                findings.append(finding("EXT_TEST_MISSING", f"test reference {reference!r} does not resolve", path=f"extension.tests[{index}]"))
    draft_dependencies = ext.get("draft_dependencies", [])
    if not isinstance(draft_dependencies, list):
        findings.append(finding("EXT_DRAFT_DEPENDENCY_TYPE", "draft_dependencies must be an array", path="extension.draft_dependencies"))
    else:
        for dependency in draft_dependencies:
            if not isinstance(dependency, str):
                findings.append(finding("EXT_DRAFT_DEPENDENCY_TYPE", "draft_dependencies entries must be strings", path="extension.draft_dependencies"))
            elif dependency not in skills:
                findings.append(finding(
                    "EXT_DRAFT_DEPENDENCY_UNKNOWN",
                    f"extension declares an unknown draft dependency {dependency!r}",
                    path="extension.draft_dependencies",
                ))
            elif skills[dependency].get("status") == "draft":
                findings.append(finding(
                    "EXT_DRAFT_DEPENDENCY",
                    f"extension declares a draft skill dependency {dependency!r}; stable use requires an approved preview decision",
                    severity="warning",
                    path="extension.draft_dependencies",
                ))
            else:
                findings.append(finding(
                    "EXT_DRAFT_DEPENDENCY_NOT_DRAFT",
                    f"{dependency!r} is not a draft skill; remove it from draft_dependencies",
                    severity="warning",
                    path="extension.draft_dependencies",
                ))
    return findings


# ---------------------------------------------------------------------------
# Deterministic routing metadata (catalog/skills.json + routing corpus)
# ---------------------------------------------------------------------------

def routing_metadata_findings(skills: dict[str, dict], cases: list[dict]) -> list[dict]:
    findings: list[dict] = []
    if not isinstance(cases, list):
        return [finding("ROUTE_CASES_TYPE", "routing cases must be an array")]
    for case in cases:
        if not isinstance(case, dict):
            findings.append(finding("ROUTE_CASE_TYPE", "routing case must be an object"))
            continue
        case_id = case.get("id")
        expected = case.get("expected_skill")
        kind = case.get("kind")
        if not _non_empty_string(case_id):
            findings.append(finding("ROUTE_CASE_ID", "routing case requires an id"))
        if not _string_member(kind, ("positive", "hard_negative", "ambiguous", "compound", "out_of_scope")):
            findings.append(finding("ROUTE_CASE_KIND", f"{case_id}: invalid kind {kind!r}"))
        if not isinstance(expected, str) or expected not in skills:
            findings.append(finding("ROUTE_CASE_SKILL", f"{case_id}: unknown expected skill {expected!r}"))
            expected = None
        alternatives = case.get("acceptable_alternatives", [])
        if not isinstance(alternatives, list):
            findings.append(finding("ROUTE_CASE_ALTERNATIVES", f"{case_id}: acceptable_alternatives must be an array"))
        else:
            for alternative in alternatives:
                if not isinstance(alternative, str) or alternative not in skills:
                    findings.append(finding("ROUTE_CASE_ALTERNATIVE", f"{case_id}: unknown alternative {alternative!r}"))
        route = skills[expected].get("routing", {}) if expected else {}
        if kind == "positive" and route.get("negative_triggers"):
            prompt = case.get("prompt")
            prompt = prompt.casefold() if isinstance(prompt, str) else ""
            for trigger in route["negative_triggers"]:
                if isinstance(trigger, str) and trigger.casefold() in prompt:
                    findings.append(finding(
                        "ROUTE_NEGATIVE_TRIGGER_IN_POSITIVE",
                        f"{case_id}: positive prompt contains {trigger!r} from its own negative triggers",
                        severity="warning",
                        case=case_id,
                    ))
        handoff = route.get("handoff")
        if handoff and (not isinstance(handoff, str) or handoff not in skills):
            findings.append(finding("ROUTE_HANDOFF_UNKNOWN", f"{case_id}: handoff target {handoff!r} is not a skill"))
    return findings


# Up to this many extra words may stand between the words of a trigger phrase
# ("review the existing requirements" matches "review the requirements").
ROUTE_PHRASE_GAP_WORDS = 2


def _phrase_matches(text: str, phrase: str) -> list[re.Match]:
    words = phrase.casefold().split()
    if not words:
        return []
    gap = r"\s+(?:[a-z0-9'-]+\s+){0,%d}" % ROUTE_PHRASE_GAP_WORDS
    pattern = r"(?<![a-z0-9])" + gap.join(re.escape(word) for word in words) + r"(?![a-z0-9])"
    return list(re.finditer(pattern, text))


def _is_negated(text: str, match: re.Match) -> bool:
    prefix = text[max(0, match.start() - 24):match.start()]
    return bool(re.search(r"\b(?:do not|don't|dont|not|never|no)(?:\s+\w+){0,3}\s*$", prefix))


def route_prompt(prompt: str, skills: dict[str, dict]) -> dict:
    """Deterministic keyword router for routing-metadata regression tests.

    This is deliberately small and transparent. It is not a model and its
    result is not a live host routing evaluation; it exists so that routing
    metadata and the fixture corpus cannot drift apart silently.

    Scoring: +2 per positive trigger match, -3 per negative trigger match, +1
    when the skill name itself appears. Matches are word-boundary matched,
    allow up to ``ROUTE_PHRASE_GAP_WORDS`` extra words inside a phrase, and a
    negated mention ("do not design the tests") counts neither as a request
    nor as a penalty. A skill is a candidate only when at least one positive
    trigger (or its name) matched; candidates are ordered by score, first
    match position, priority and name. The routed skill is the first
    candidate with a score above zero; a prompt that matches only negative
    triggers, or whose best candidate is not positive, routes nowhere.
    """
    text = prompt.casefold() if isinstance(prompt, str) else ""
    scores: dict[str, int] = {}
    first_position: dict[str, int] = {}
    for name, entry in skills.items():
        routing = entry.get("routing", {})
        score = 0
        requested = False
        for trigger in routing.get("triggers", []):
            if not isinstance(trigger, str):
                continue
            for match in _phrase_matches(text, trigger):
                if _is_negated(text, match):
                    continue
                score += 2
                requested = True
                first_position.setdefault(name, match.start())
        for negative in routing.get("negative_triggers", []):
            if not isinstance(negative, str):
                continue
            for match in _phrase_matches(text, negative):
                if _is_negated(text, match):
                    continue
                score -= 3
                first_position.setdefault(name, match.start())
        if _phrase_matches(text, name):
            score += 1
            requested = True
        if requested:
            scores[name] = score
    best = sorted(
        scores.items(),
        key=lambda item: (
            -item[1],
            first_position.get(item[0], 10**9),
            skills[item[0]].get("routing", {}).get("priority", 0) * -1,
            item[0],
        ),
    )
    if not best or best[0][1] <= 0:
        return {"skill": None, "score": 0, "candidates": [name for name, _ in best[:3]]}
    return {"skill": best[0][0], "score": best[0][1], "candidates": [name for name, _ in best[:3]]}
