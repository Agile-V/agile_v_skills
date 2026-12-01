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
# Requirements envelope v2 (schemas/REQUIREMENTS.v2.schema.json)
# ---------------------------------------------------------------------------

def _placeholder_in(value: str) -> str | None:
    match = PLACEHOLDER_RE.search(value)
    return match.group(0) if match else None


def _vague_terms(value: str) -> list[str]:
    lowered = value.casefold()
    return [term for term in VAGUE_TERMS if re.search(rf"\b{re.escape(term)}\b", lowered)]


def requirements_scope_findings(instance: dict) -> list[dict]:
    """Check the document-level scope/non-goals contract.

    Scope is stored once per baseline. A missing non-goals declaration is an
    error, not something a consumer may backfill: historical records remain
    ``unknown`` rather than silently gaining an approved exclusion.
    """
    findings: list[dict] = []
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
    if declared is not None and declared != record_digest(scope):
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
    requirements = instance.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        return findings + [finding("REQUIREMENTS_MISSING", "requirements must contain at least one requirement", path="requirements")]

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
        "scope_digest": record_digest(instance.get("scope", {})),
        "errors": sum(1 for item in findings if item["severity"] == "error"),
        "warnings": sum(1 for item in findings if item["severity"] == "warning"),
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Execution plans (schemas/EXECUTION_PLAN.schema.json)
# ---------------------------------------------------------------------------

def _normalize_scope_path(raw: str) -> str | None:
    if not _non_empty_string(raw):
        return None
    value = raw.strip()
    if value.startswith(("/", "~")) or "\\" in value or re.match(r"^[A-Za-z]:", value):
        return None
    normalized = posixpath.normpath(value)
    if normalized in {".", ".."} or normalized.startswith("../"):
        return None
    # An ambiguous glob matches an unbounded tree; reject it as a write claim.
    if normalized.strip("*?[]/") == "":
        return None
    return normalized


def _glob_prefix(pattern: str) -> str:
    positions = [pattern.find(token) for token in ("*", "?", "[") if token in pattern]
    prefix = pattern[: min(positions)] if positions else pattern
    if "/" in prefix:
        prefix = prefix.rsplit("/", 1)[0]
    else:
        prefix = ""
    return prefix


def scope_paths_overlap(left: str, right: str) -> bool:
    """Conservative overlap check for two normalized write-scope entries."""
    if left == right:
        return True
    left_glob = any(token in left for token in "*?[")
    right_glob = any(token in right for token in "*?[")
    if not left_glob and not right_glob:
        return left.startswith(right + "/") or right.startswith(left + "/")
    if left_glob and not right_glob and fnmatch.fnmatchcase(right, left):
        return True
    if right_glob and not left_glob and fnmatch.fnmatchcase(left, right):
        return True
    left_prefix = _glob_prefix(left)
    right_prefix = _glob_prefix(right)
    if left_prefix == right_prefix:
        return True
    return left_prefix.startswith(right_prefix + "/") or right_prefix.startswith(left_prefix + "/")


def _dependency_closure(nodes: dict[str, dict]) -> dict[str, set[str]]:
    closure: dict[str, set[str]] = {}

    def visit(node_id: str, stack: set[str]) -> set[str]:
        if node_id in closure:
            return closure[node_id]
        if node_id in stack:
            return set()
        result: set[str] = set()
        for dependency in nodes[node_id].get("depends_on", []):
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
        if not _non_empty_string(node_id) or not re.fullmatch(r"TASK-[A-Z0-9-]+", str(node_id)):
            findings.append(finding("PLAN_NODE_ID_INVALID", f"invalid task id {node_id!r}", path=f"{path}.id"))
            continue
        if node_id in nodes:
            findings.append(finding("DUPLICATE_TASK_ID", f"duplicate task id {node_id}", path=f"{path}.id"))
            continue
        nodes[node_id] = node
    for index, node in enumerate(nodes_list):
        if not isinstance(node, dict) or node.get("id") not in nodes:
            continue
        node_id = node["id"]
        path = f"nodes[{index}]"
        dependencies = node.get("depends_on", [])
        if not isinstance(dependencies, list):
            findings.append(finding("DEPENDENCY_TYPE", "depends_on must be an array", path=f"{path}.depends_on"))
            dependencies = []
        for dependency in dependencies:
            if dependency == node_id:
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
                normalized = _normalize_scope_path(raw) if isinstance(raw, str) else None
                if normalized is None:
                    findings.append(finding("WRITE_SCOPE_INVALID", f"invalid or ambiguous write scope {raw!r}", path=f"{path}.write_scope[{scope_index}]"))
                else:
                    normalized_scope.append(normalized)
        resources = node.get("resources", [])
        if not isinstance(resources, list):
            findings.append(finding("RESOURCE_TYPE", "resources must be an array", path=f"{path}.resources"))
            resources = []
        for resource_index, resource in enumerate(resources):
            if not isinstance(resource, str) or not RESOURCE_RE.fullmatch(resource):
                findings.append(finding("RESOURCE_INVALID", f"invalid resource identifier {resource!r}", path=f"{path}.resources[{resource_index}]"))
        evidence = node.get("expected_evidence")
        if not isinstance(evidence, list) or not evidence:
            findings.append(finding("EXPECTED_EVIDENCE_MISSING", f"{node_id} must declare expected evidence", path=f"{path}.expected_evidence"))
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
        if node.get("expected_evidence") and "test_execution" in node["expected_evidence"] and "observed_test_outcome" not in node["expected_evidence"]:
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
        for dependency in nodes[node_id].get("depends_on", []):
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
        left = nodes[left_id]
        left_scope = [s for s in (_normalize_scope_path(item) for item in left.get("write_scope", [])) if s]
        left_resources = set(left.get("resources", []) if isinstance(left.get("resources"), list) else [])
        for right_id in ids[left_index + 1:]:
            if right_id in closure.get(left_id, set()) or left_id in closure.get(right_id, set()):
                continue
            right = nodes[right_id]
            right_scope = [s for s in (_normalize_scope_path(item) for item in right.get("write_scope", [])) if s]
            for left_path in left_scope:
                for right_path in right_scope:
                    if scope_paths_overlap(left_path, right_path):
                        findings.append(finding(
                            "WRITE_SCOPE_OVERLAP",
                            f"independent tasks {left_id} and {right_id} both write {left_path} / {right_path}",
                            path="nodes",
                        ))
            right_resources = set(right.get("resources", []) if isinstance(right.get("resources"), list) else [])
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
    """Return task IDs whose dependencies are all completed, in stable order."""
    completed_set = set(completed)
    frontier = []
    for node in plan.get("nodes", []):
        node_id = node.get("id")
        if node_id in completed_set:
            continue
        if all(dep in completed_set for dep in node.get("depends_on", [])):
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


def dod_policy_findings(policy: dict) -> list[dict]:
    findings: list[dict] = []
    if policy.get("schema_version") != "1.0":
        findings.append(finding("DOD_SCHEMA_VERSION", "Definition of Done schema_version must be '1.0'", path="schema_version"))
    for field in ("policy_id", "baseline_ref", "owner_role"):
        if not _non_empty_string(policy.get(field)):
            findings.append(finding("DOD_FIELD_MISSING", f"{field} is required", path=field))
    if policy.get("risk_level") not in RISK_ORDER:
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
        if not _non_empty_string(check_id) or not re.fullmatch(r"DOD-[A-Z0-9-]+", str(check_id)):
            findings.append(finding("DOD_CHECK_ID_INVALID", f"invalid check id {check_id!r}", path=f"{path}.id"))
        elif check_id in seen:
            findings.append(finding("DOD_CHECK_DUPLICATE", f"duplicate check id {check_id}", path=f"{path}.id"))
        else:
            seen.add(check_id)
        kind = check.get("kind")
        if kind not in {"command", "inspection", "measurement", "manual"}:
            findings.append(finding("DOD_CHECK_KIND_INVALID", f"invalid check kind {kind!r}", path=f"{path}.kind"))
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
            if check.get("category") == "test":
                effective_scope = check.get("allow_write_scope", [])
                if not isinstance(effective_scope, list):
                    findings.append(finding("DOD_WRITE_SCOPE_TYPE", "allow_write_scope must be an array", path=f"{path}.allow_write_scope"))
                if not check.get("selector"):
                    findings.append(finding("DOD_TEST_SELECTOR_MISSING", "test checks require an explicit selector", path=f"{path}.selector"))
                expected = check.get("expected", {})
                if not isinstance(expected, dict):
                    findings.append(finding("DOD_EXPECTED_TYPE", "expected must be an object", path=f"{path}.expected"))
                elif expected.get("min_executed") is not None and (not _is_int(expected["min_executed"]) or expected["min_executed"] < 1):
                    findings.append(finding("DOD_ZERO_TEST_ALLOWED", "expected.min_executed must be at least 1", path=f"{path}.expected.min_executed"))
                elif expected.get("min_executed") is None:
                    findings.append(finding("DOD_MIN_EXECUTED_MISSING", "test checks must declare expected.min_executed >= 1", path=f"{path}.expected.min_executed"))
        thresholds = check.get("thresholds", [])
        if not isinstance(thresholds, list):
            findings.append(finding("DOD_THRESHOLD_TYPE", "thresholds must be an array", path=f"{path}.thresholds"))
        else:
            for threshold_index, threshold in enumerate(thresholds):
                tpath = f"{path}.thresholds[{threshold_index}]"
                if not isinstance(threshold, dict):
                    findings.append(finding("DOD_THRESHOLD_INVALID", "threshold must be an object", path=tpath))
                    continue
                if not _non_empty_string(threshold.get("metric")):
                    findings.append(finding("DOD_THRESHOLD_METRIC", "threshold.metric is required", path=f"{tpath}.metric"))
                if threshold.get("operator") not in DOD_OPERATORS:
                    findings.append(finding("DOD_THRESHOLD_OPERATOR", "threshold.operator must be ge/gt/le/lt/eq/neq", path=f"{tpath}.operator"))
                if not isinstance(threshold.get("value"), (int, float)) or isinstance(threshold.get("value"), bool):
                    findings.append(finding("DOD_THRESHOLD_VALUE", "threshold.value must be numeric", path=f"{tpath}.value"))
        required_for = check.get("required_for", RISK_ORDER)
        if not isinstance(required_for, list) or not required_for or any(level not in RISK_ORDER for level in required_for):
            findings.append(finding("DOD_REQUIRED_FOR_INVALID", "required_for must be a non-empty list of L0-L4", path=f"{path}.required_for"))
        if check.get("category") == "test" or kind == "measurement":
            behavioral += 1
        if not _non_empty_string(check.get("description")):
            findings.append(finding("DOD_DESCRIPTION_MISSING", "check.description is required", path=f"{path}.description"))
    if behavioral == 0:
        findings.append(finding("DOD_NO_BEHAVIORAL_CHECK", "at least one test or measurement check is required; a build-only DoD cannot prove behavior"))
    return findings


def _thresholds_for(check: dict, measurements: dict[str, float]) -> tuple[list[dict], set[str]]:
    findings: list[dict] = []
    applied: set[str] = set()
    for threshold in check.get("thresholds", []):
        metric = threshold.get("metric")
        if metric is None:
            continue
        if metric not in measurements:
            findings.append(finding("THRESHOLD_NOT_APPLIED", f"measurement {metric!r} missing for check {check.get('id')}", metric=metric))
            continue
        applied.add(metric)
        operator = threshold.get("operator")
        comparator = DOD_OPERATORS.get(operator)
        if comparator is None:
            findings.append(finding("THRESHOLD_OPERATOR_INVALID", f"unknown operator {operator!r}", metric=metric))
            continue
        if not comparator(measurements[metric], threshold.get("value")):
            findings.append(finding(
                "THRESHOLD_FAILED",
                f"{metric}={measurements[metric]} does not satisfy {operator} {threshold.get('value')}",
                metric=metric,
            ))
    return findings, applied


def dod_result_findings(policy: dict, result: dict, *, current_subject_digest: str | None = None) -> list[dict]:
    """Evaluate recorded command results against a DoD policy.

    Detects zero-test passes, skipped required checks, stale/wrong-subject
    results, changed subjects, missing measurements and applied thresholds.
    """
    findings: list[dict] = []
    policy_findings = dod_policy_findings(policy)
    if policy_findings:
        return policy_findings
    checks = {check["id"]: check for check in policy["checks"]}
    results = result.get("results")
    if not isinstance(results, list):
        return [finding("DOD_RESULTS_MISSING", "results must contain the recorded check outcomes", path="results")]
    seen: set[str] = set()
    for index, item in enumerate(results):
        path = f"results[{index}]"
        if not isinstance(item, dict):
            findings.append(finding("DOD_RESULT_TYPE", "result must be an object", path=path))
            continue
        check_id = item.get("check_id")
        if check_id not in checks:
            findings.append(finding("DOD_UNKNOWN_CHECK", f"result for unknown check {check_id!r}", path=f"{path}.check_id"))
            continue
        if check_id in seen:
            findings.append(finding("DOD_DUPLICATE_RESULT", f"duplicate result for {check_id}", path=f"{path}.check_id"))
            continue
        seen.add(check_id)
        check = checks[check_id]
        status = item.get("status")
        if status not in {"pass", "fail", "skipped", "error"}:
            findings.append(finding("DOD_RESULT_STATUS", f"invalid result status {status!r}", path=f"{path}.status"))
        if item.get("subject_digest_before") != item.get("subject_digest_after"):
            findings.append(finding("SUBJECT_CHANGED", f"{check_id}: subject digest changed during execution", path=path))
        if current_subject_digest is not None and item.get("subject_digest_after") != current_subject_digest:
            findings.append(finding("STALE_RESULT", f"{check_id}: result subject does not match the current subject", path=path))
        if status == "pass":
            expected = check.get("expected", {})
            exit_code = item.get("exit_code")
            if "exit_code" in expected and exit_code != expected["exit_code"]:
                findings.append(finding("FALSE_GREEN", f"{check_id}: pass claimed with exit code {exit_code}", path=path))
            executed = item.get("executed_tests")
            minimum = expected.get("min_executed")
            if minimum is not None:
                if not isinstance(executed, int):
                    findings.append(finding("UNKNOWN_TEST_COUNT", f"{check_id}: executed_tests missing for a zero-test guard", path=path))
                elif executed < minimum:
                    findings.append(finding("TEST_ZERO", f"{check_id}: {executed} tests executed, minimum is {minimum}", path=path))
            if item.get("skipped_tests"):
                findings.append(finding("TEST_SELECTION_INCOMPLETE", f"{check_id}: {item.get('skipped_tests')} required tests skipped", path=path))
            measurements = item.get("measurements", [])
            if not isinstance(measurements, list):
                findings.append(finding("DOD_MEASUREMENT_TYPE", "measurements must be an array", path=f"{path}.measurements"))
                measurements = []
            measurement_map = {
                entry.get("name"): entry.get("value")
                for entry in measurements
                if isinstance(entry, dict) and isinstance(entry.get("name"), str)
                and isinstance(entry.get("value"), (int, float)) and not isinstance(entry.get("value"), bool)
            }
            threshold_findings, applied = _thresholds_for(check, measurement_map)
            findings.extend(threshold_findings)
            for threshold in check.get("thresholds", []):
                if threshold.get("metric") not in applied and not any(
                    finding_["code"] == "THRESHOLD_NOT_APPLIED" and finding_.get("metric") == threshold.get("metric")
                    for finding_ in findings
                ):
                    findings.append(finding("THRESHOLD_NOT_APPLIED", f"{check_id}: threshold metric was not applied", path=path))
        elif status in {"skipped", "error"}:
            if check.get("category") == "test" or check.get("kind") == "measurement":
                findings.append(finding("REQUIRED_CHECK_NOT_EXECUTED", f"{check_id}: required check ended {status}", path=path))
        elif status == "fail":
            findings.append(finding("CHECK_FAILED", f"{check_id}: check failed", path=path))
        if not _non_empty_string(item.get("evidence_ref")):
            findings.append(finding("EVIDENCE_MISSING", f"{check_id}: result has no evidence reference", path=path))
    for check_id in checks:
        if check_id not in seen:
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


def _edge_pairs(graph: dict) -> tuple[dict[str, dict], list[dict]]:
    nodes = {node.get("id"): node for node in graph.get("nodes", []) if isinstance(node, dict)}
    edges = [edge for edge in graph.get("edges", []) if isinstance(edge, dict)]
    return nodes, edges


def _pairs(edges: list[dict], relation: str) -> set[tuple[str, str]]:
    return {(edge.get("source"), edge.get("target")) for edge in edges if edge.get("relation") == relation}


def trace_graph_findings(graph: dict, stage: str) -> list[dict]:
    """Validate the lineage required at a lifecycle stage.

    A complete graph never proves semantic satisfaction. These checks only
    answer whether the required typed lineage exists for the stage.
    """
    if stage not in TRACE_STAGES:
        return [finding("TRACE_STAGE_INVALID", f"unknown trace stage {stage!r}", stage=stage)]
    nodes, edges = _edge_pairs(graph)
    findings: list[dict] = []
    if not nodes:
        return [finding("TRACE_NODES_MISSING", "trace graph has no nodes")]
    for edge in edges:
        if edge.get("source") not in nodes or edge.get("target") not in nodes:
            findings.append(finding(
                "TRACE_ENDPOINT_MISSING",
                f"edge {edge.get('source')} -> {edge.get('target')} references an undeclared node",
                path="edges",
            ))
    requirements = {node_id: node for node_id, node in nodes.items() if node.get("type") == "requirement"}
    artifacts = {node_id: node for node_id, node in nodes.items() if node.get("type") == "artifact"}
    tests = {node_id: node for node_id, node in nodes.items() if node.get("type") == "test_case"}
    verifications = {node_id: node for node_id, node in nodes.items() if node.get("type") == "verification"}
    releases = {node_id: node for node_id, node in nodes.items() if node.get("type") == "release"}
    signals = {node_id: node for node_id, node in nodes.items() if node.get("type") == "signal"}
    incidents = {node_id: node for node_id, node in nodes.items() if node.get("type") == "incident"}
    change_requests = {node_id: node for node_id, node in nodes.items() if node.get("type") == "change_request"}
    implements = _pairs(edges, "implements")
    verifies = _pairs(edges, "verifies")
    evaluates = _pairs(edges, "evaluates")
    includes = _pairs(edges, "includes")
    included_in = _pairs(edges, "included_in")
    triggers = _pairs(edges, "triggers")
    evidenced_by = _pairs(edges, "evidenced_by")
    identifies = _pairs(edges, "identifies")
    derived_from = _pairs(edges, "derived_from")

    if stage == "gate_1":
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

    if stage == "build":
        baselined = {req_id for req_id, req in requirements.items() if req.get("state") == "baselined" and req.get("baseline_id")}
        if not baselined:
            findings.append(finding("BASELINE_MISSING", "no baselined requirement node is available as a build input"))
        for req_id in baselined:
            if not any(target == req_id for _, target in includes):
                findings.append(finding("BASELINE_INCLUSION_MISSING", f"{req_id} is not included by a baseline node", node=req_id))
        for artifact_id, artifact in artifacts.items():
            if artifact.get("state") in {"draft", "draft_persisted"}:
                findings.append(finding("BUILD_ARTIFACT_NOT_FINAL", f"{artifact_id} is still a draft artifact", node=artifact_id))
        return findings

    if stage == "gate_2":
        baselined = {req_id for req_id, req in requirements.items() if req.get("state") == "baselined"}
        for req_id in baselined:
            if not any(target == req_id for _, target in implements):
                findings.append(finding("REQUIREMENT_NOT_IMPLEMENTED", f"{req_id} has no artifact implements edge", node=req_id))
            if not any(target == req_id for _, target in verifies):
                findings.append(finding("REQUIREMENT_NOT_TESTED", f"{req_id} has no test_case verifies edge", node=req_id))
        for artifact_id in artifacts:
            if not any(source == artifact_id for source, _ in implements):
                findings.append(finding("ORPHAN_ARTIFACT", f"{artifact_id} does not implement any baselined requirement", node=artifact_id))
        for test_id in tests:
            if not any(source == test_id for source, _ in verifies):
                findings.append(finding("ORPHAN_TEST", f"{test_id} does not verify any baselined requirement", node=test_id))
        for verification_id in verifications:
            if not any(source == verification_id for source, _ in evaluates):
                findings.append(finding("VERIFICATION_NOT_BOUND", f"{verification_id} does not evaluate an artifact or test case", node=verification_id))
        for artifact_id in artifacts:
            locators = [edge for edge in edges if edge.get("source") == artifact_id and edge.get("relation") == "evidenced_by"]
            if artifact_id and not locators:
                findings.append(finding(
                    "ARTIFACT_EVIDENCE_MISSING",
                    f"{artifact_id} has no evidenced_by edge to an evidence or verification node",
                    severity="warning",
                    node=artifact_id,
                ))
        return findings

    if stage == "release":
        if not releases:
            findings.append(finding("RELEASE_NODE_MISSING", "no release node exists to bind the release payload"))
        for artifact_id in artifacts:
            if not any(source == artifact_id for source, _ in included_in) and not any(
                target == artifact_id for _, target in includes
            ):
                findings.append(finding("RELEASE_PAYLOAD_INCOMPLETE", f"{artifact_id} is not included in a release payload", node=artifact_id))
        for release_id in releases:
            if not any(source == release_id for source, _ in triggers):
                findings.append(finding("RELEASE_SIGNAL_MISSING", f"{release_id} triggers no monitored signal", node=release_id))
        return findings

    if stage == "operate":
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
            if not any(source == change_id for source, _ in _pairs(edges, "evaluates_change_to")):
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
    if threshold.get("operator") not in DOD_OPERATORS:
        findings.append(finding("OPERATIONAL_THRESHOLD_OPERATOR", "threshold.operator must be ge/gt/le/lt/eq/neq", path="threshold.operator"))
    if not isinstance(threshold.get("value"), (int, float)) or isinstance(threshold.get("value"), bool):
        findings.append(finding("OPERATIONAL_THRESHOLD_VALUE", "threshold.value must be numeric", path="threshold.value"))
    if not isinstance(threshold.get("window"), str) or not DURATION_RE.fullmatch(threshold.get("window", "")):
        findings.append(finding("OPERATIONAL_THRESHOLD_WINDOW", "threshold.window must be a duration such as 15m or 24h", path="threshold.window"))
    return findings


def operational_acceptance_findings(instance: dict) -> list[dict]:
    findings: list[dict] = []
    if instance.get("schema_version") != "1.0":
        findings.append(finding("OPERATIONAL_SCHEMA_VERSION", "operational acceptance schema_version must be '1.0'", path="schema_version"))
    findings += _required_strings(instance, ("requirement_ref", "owner_role"))
    ref = instance.get("requirement_ref")
    if isinstance(ref, str) and not REQUIREMENT_REF_RE.fullmatch(ref):
        findings.append(finding("OPERATIONAL_REQUIREMENT_REF", "requirement_ref must be REQ-XXXX@revision", path="requirement_ref"))
    kind = instance.get("artifact_kind")
    if kind not in {"software_service", "library", "firmware", "pcb"}:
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
            "signal", "measurement_ref", "observed_behavior", "image_digest", "board_revision",
            "bootloader_revision", "target_hardware", "recovery_path", "bench_or_hil_ref",
            "rollback_plan_ref", "rollback_verification_ref",
        ))
        if not _is_digest(instance.get("image_digest")):
            findings.append(finding("OPERATIONAL_IMAGE_DIGEST", "firmware image_digest must be a full sha256 digest", path="image_digest"))
    elif kind == "pcb":
        findings += _required_strings(instance, ("archive_digest", "revision", "bom_ref", "fabrication_scope", "receiving_inspection", "bring_up_plan", "containment_plan"))
        if not _is_digest(instance.get("archive_digest")):
            findings.append(finding("OPERATIONAL_ARCHIVE_DIGEST", "PCB archive_digest must be a full sha256 digest", path="archive_digest"))
        if instance.get("fabrication_authorized") is not True:
            findings.append(finding(
                "OPERATIONAL_PCB_AUTHORIZATION",
                "PCB fabrication requires an explicit human authorization reference and scope",
                path="fabrication_authorized",
            ))
        if not _non_empty_string(instance.get("fabrication_authorization_ref")):
            findings.append(finding("OPERATIONAL_PCB_AUTH_REF", "fabrication_authorization_ref is required for PCB work", path="fabrication_authorization_ref"))
    if instance.get("synthetic") is True and not _non_empty_string(instance.get("synthetic_label")):
        findings.append(finding("OPERATIONAL_SYNTHETIC_LABEL", "synthetic readings must be explicitly labelled", path="synthetic_label"))
    return findings


# ---------------------------------------------------------------------------
# Cycle review / Evolve (schemas/CYCLE_REVIEW.schema.json)
# ---------------------------------------------------------------------------

def cycle_review_findings(instance: dict, *, current_baseline_ref: str | None = None) -> list[dict]:
    findings: list[dict] = []
    if instance.get("schema_version") != "1.0":
        findings.append(finding("CYCLE_SCHEMA_VERSION", "cycle review schema_version must be '1.0'", path="schema_version"))
    for field in ("cycle_id", "task_id", "review_date", "review_kind"):
        if not _non_empty_string(instance.get(field)):
            findings.append(finding("CYCLE_FIELD_MISSING", f"{field} is required", path=field))
    if instance.get("review_kind") not in {"release", "merge", "batch", "incident"}:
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
        if metric.get("value") is None and metric.get("missing_data") is not True:
            findings.append(finding("CYCLE_METRIC_MISSING", f"{metric['name']}: missing values must be declared, not treated as zero", path=f"{path}.value"))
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
            if current_baseline_ref and improvement.get("effective_baseline_ref") == current_baseline_ref:
                findings.append(finding("SAME_TASK_CONTROL_CHANGE", f"{improvement_id}: cannot change the controls of the baseline under review", path=f"{path}.effective_baseline_ref"))
        if improvement.get("status") == "validated" and not improvement.get("effectiveness_evidence"):
            findings.append(finding("CYCLE_EFFECTIVENESS_MISSING", f"{improvement_id}: validated status requires effectiveness evidence", path=f"{path}.effectiveness_evidence"))
        if improvement.get("status") not in {"proposed", "approved", "deployed", "validated", "rejected"}:
            findings.append(finding("CYCLE_IMPROVEMENT_STATUS", f"{improvement_id}: invalid status", path=f"{path}.status"))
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


# ---------------------------------------------------------------------------
# Extension manifests (extensions/manifest.schema.json)
# ---------------------------------------------------------------------------

EXTENSION_KINDS = {"evidence_profile", "review_lens", "dod_check", "domain_profile", "template", "router_metadata"}


def extension_manifest_findings(manifest: dict, *, skills: dict[str, dict], file_exists=None, file_digest=None) -> list[dict]:
    """Validate an extension without importing or executing it.

    ``file_exists`` and ``file_digest`` are injected callables so this module
    stays free of filesystem policy; ``tools/check_extensions.py`` supplies
    path-confined implementations.
    """
    findings: list[dict] = []
    if manifest.get("schema_version") != "1.0":
        findings.append(finding("EXT_SCHEMA_VERSION", "extension schema_version must be '1.0'", path="schema_version"))
    ext = manifest.get("extension", manifest)
    if not isinstance(ext, dict):
        return findings + [finding("EXT_TYPE", "extension must be an object", path="extension")]
    for field in ("id", "version", "kind", "interface_range", "entry_path", "owner"):
        if not _non_empty_string(ext.get(field)):
            findings.append(finding("EXT_FIELD_MISSING", f"{field} is required", path=f"extension.{field}"))
    activation = ext.get("activation")
    if not isinstance(activation, dict) or not _non_empty_string(activation.get("condition")):
        findings.append(finding("EXT_ACTIVATION_MISSING", "activation.condition is required", path="extension.activation.condition"))
    elif not _non_empty_string(activation.get("trusted_config_ref")):
        findings.append(finding(
            "EXT_ACTIVATION_TRUST",
            "activation must name trusted configuration outside candidate write authority",
            path="extension.activation.trusted_config_ref",
        ))
    if ext.get("kind") not in EXTENSION_KINDS:
        findings.append(finding("EXT_KIND_INVALID", f"unknown extension kind {ext.get('kind')!r}", path="extension.kind"))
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
    if not isinstance(supported, list) or not supported or any(level not in RISK_ORDER for level in supported):
        findings.append(finding("EXT_RISK_INVALID", "supported_risk_levels must be a non-empty subset of L0-L4", path="extension.supported_risk_levels"))
    domains = ext.get("supported_domains")
    if domains is not None:
        allowed_domains = {"generic", "software", "firmware", "pcb"}
        if not isinstance(domains, list) or any(item not in allowed_domains for item in domains):
            findings.append(finding("EXT_DOMAIN_INVALID", "supported_domains must be a subset of generic/software/firmware/pcb", path="extension.supported_domains"))
    tests = ext.get("tests", [])
    if not isinstance(tests, list) or not tests:
        findings.append(finding("EXT_TESTS_MISSING", "extensions require test references", path="extension.tests"))
    draft_dependencies = ext.get("draft_dependencies", [])
    if not isinstance(draft_dependencies, list):
        findings.append(finding("EXT_DRAFT_DEPENDENCY_TYPE", "draft_dependencies must be an array", path="extension.draft_dependencies"))
    else:
        for dependency in draft_dependencies:
            if not isinstance(dependency, str):
                findings.append(finding("EXT_DRAFT_DEPENDENCY_TYPE", "draft_dependencies entries must be strings", path="extension.draft_dependencies"))
            elif dependency in skills:
                findings.append(finding(
                    "EXT_DRAFT_DEPENDENCY",
                    f"extension declares a draft skill dependency {dependency!r}; stable use requires an approved preview decision",
                    severity="warning",
                    path="extension.draft_dependencies",
                ))
            else:
                findings.append(finding(
                    "EXT_DRAFT_DEPENDENCY_UNKNOWN",
                    f"extension declares an unknown draft dependency {dependency!r}",
                    path="extension.draft_dependencies",
                ))
    return findings


# ---------------------------------------------------------------------------
# Deterministic routing metadata (catalog/skills.json + routing corpus)
# ---------------------------------------------------------------------------

def routing_metadata_findings(skills: dict[str, dict], cases: list[dict]) -> list[dict]:
    findings: list[dict] = []
    for case in cases:
        if not isinstance(case, dict):
            findings.append(finding("ROUTE_CASE_TYPE", "routing case must be an object"))
            continue
        case_id = case.get("id")
        expected = case.get("expected_skill")
        kind = case.get("kind")
        if not _non_empty_string(case_id):
            findings.append(finding("ROUTE_CASE_ID", "routing case requires an id"))
        if kind not in {"positive", "hard_negative", "ambiguous", "compound", "out_of_scope"}:
            findings.append(finding("ROUTE_CASE_KIND", f"{case_id}: invalid kind {kind!r}"))
        if expected not in skills:
            findings.append(finding("ROUTE_CASE_SKILL", f"{case_id}: unknown expected skill {expected!r}"))
        alternatives = case.get("acceptable_alternatives", [])
        if not isinstance(alternatives, list):
            findings.append(finding("ROUTE_CASE_ALTERNATIVES", f"{case_id}: acceptable_alternatives must be an array"))
        else:
            for alternative in alternatives:
                if alternative not in skills:
                    findings.append(finding("ROUTE_CASE_ALTERNATIVE", f"{case_id}: unknown alternative {alternative!r}"))
        route = skills.get(expected, {}).get("routing", {})
        if kind == "positive" and route.get("negative_triggers"):
            prompt = (case.get("prompt") or "").casefold()
            for trigger in route["negative_triggers"]:
                if isinstance(trigger, str) and trigger.casefold() in prompt:
                    findings.append(finding(
                        "ROUTE_NEGATIVE_TRIGGER_IN_POSITIVE",
                        f"{case_id}: positive prompt contains {trigger!r} from its own negative triggers",
                        severity="warning",
                        case=case_id,
                    ))
        handoff = route.get("handoff")
        if handoff and handoff not in skills:
            findings.append(finding("ROUTE_HANDOFF_UNKNOWN", f"{case_id}: handoff target {handoff!r} is not a skill"))
    return findings


def _phrase_matches(text: str, phrase: str) -> list[re.Match]:
    pattern = r"(?<![a-z0-9])" + re.escape(phrase.casefold()) + r"(?![a-z0-9])"
    return list(re.finditer(pattern, text))


def _is_negated(text: str, match: re.Match) -> bool:
    prefix = text[max(0, match.start() - 24):match.start()]
    return bool(re.search(r"\b(?:do not|don't|dont|not|never|no)(?:\s+\w+){0,3}\s*$", prefix))


def route_prompt(prompt: str, skills: dict[str, dict]) -> dict:
    """Deterministic keyword router for routing-metadata regression tests.

    This is deliberately small and transparent. It is not a model and its
    result is not a live host routing evaluation; it exists so that routing
    metadata and the fixture corpus cannot drift apart silently. Positive
    triggers are word-boundary matched and a negated mention ("do not design
    the tests") does not count as a request.
    """
    text = (prompt or "").casefold()
    scores: dict[str, int] = {}
    first_position: dict[str, int] = {}
    for name, entry in skills.items():
        routing = entry.get("routing", {})
        score = 0
        for trigger in routing.get("triggers", []):
            if not isinstance(trigger, str):
                continue
            for match in _phrase_matches(text, trigger):
                if _is_negated(text, match):
                    continue
                score += 2
                first_position.setdefault(name, match.start())
        for negative in routing.get("negative_triggers", []):
            if not isinstance(negative, str):
                continue
            for match in _phrase_matches(text, negative):
                score -= 3
                first_position.setdefault(name, match.start())
        if _phrase_matches(text, name):
            score += 1
        if score:
            scores[name] = score
    if not scores:
        return {"skill": None, "score": 0, "candidates": []}
    best = sorted(
        scores.items(),
        key=lambda item: (
            -item[1],
            first_position.get(item[0], 10**9),
            skills[item[0]].get("routing", {}).get("priority", 0) * -1,
            item[0],
        ),
    )
    return {"skill": best[0][0], "score": best[0][1], "candidates": [name for name, _ in best[:3]]}
