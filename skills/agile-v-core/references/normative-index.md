# Agile V normative index (one hop)

This is a navigation aid for `agile-v-core`; the canonical contracts in the
repository are authoritative. Load only the contract needed by the current
stage and task.

| Topic | Canonical source |
|---|---|
| Canonical lifecycle | `docs/agile-v-runtime/03_CANONICAL_LIFECYCLE_CONTRACT.md` |
| Risk classification and independence floor | `docs/agile-v-runtime/04_RISK_CLASSIFICATION.md` |
| Evidence admission and frozen baseline | `docs/agile-v-runtime/07_EVIDENCE_ADMISSION_CONTRACT.md` |
| Independence classes `I0`-`I4` | `docs/agile-v-runtime/08_INDEPENDENCE_CLASSES.md` |
| Workflow route and status | `docs/agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md` |
| Execution plan, DoD and trace | `docs/agile-v-runtime/20_EXECUTION_PLAN_DOD_AND_TRACE.md` |
| Review lenses and bounded loops | `docs/agile-v-runtime/21_REVIEW_LENSES_AND_BOUNDED_LOOPS.md` |
| Operational acceptance and cycle review | `docs/agile-v-runtime/22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md` |
| Formal assurance (optional, additive) | `docs/agile-v-runtime/23_FORMAL_ASSURANCE.md` |
| Contract version registry | `contracts/versions.yaml` |
| Requirements v2 envelope | `schemas/REQUIREMENTS.v2.schema.json` |
| Workflow status projection | `schemas/WORKFLOW_STATUS.schema.json` |
| Quality gates / Definition of Done rules | `red-team-verifier/references/quality-gates.md` (standard pack) or `agile-v-quality-gates/SKILL.md` (standalone) |
| Control matrix and bounded repair defaults | `agile-v-pipeline/references/control-matrix.md` (standard pack) or `agile-v-control-matrix/SKILL.md` (standalone) |
| Formal proof evidence schema | `schemas/FORMAL_PROOF_EVIDENCE.schema.json` |
| Release manifest / digests | `release/assurance-digests.json` |

## Deterministic checkers

Where the consuming environment provides the repository checkers
(`tools/check_requirements.py`, `tools/check_execution_plan.py`,
`tools/check_definition_of_done.py`, `tools/check_trace.py`,
`tools/check_workflow_records.py`), run the applicable one against the durable
record and attach its output as evidence. If a checker or trusted provider is
unavailable, record the check as `NOT_AVAILABLE` (never a pass) and perform the
listed checks manually; do not guess a result or install an unapproved runtime.
Reference-semantics success is record conformance, not live enforcement or
permission to advance.

## Packaged references

The standard production package ships the generated absorbed role references
inside the ten retained entries. A generated copy is digest-pinned to its
canonical source and has no independent authority. Hand-authored core
references (`values-and-principles.md`, this index) are packaged with
`agile-v-core` and are read only on demand.

## Standard ten-entry route (`agile-v-production-delivery`)

`agile-v-core`, `requirement-architect`, `logic-gatekeeper`, `agile-v-pipeline`,
`build-agent`, `test-designer`, `red-team-verifier`, `release-manager`,
`observability-planner`, `agile-v-lifecycle`. Absorbed role instructions are in
each retained skill's on-demand `references/`; legacy standalone IDs remain
installable through the `agile-v-production-delivery-legacy` compatibility pack.

## Standalone compatibility IDs

Where a standard-pack directory does not exist, the retained skill's generated
reference carries the same canonical guidance:

| Compatibility skill | Standard-pack location |
|---|---|
| `agile-v-quality-gates` | `red-team-verifier/references/quality-gates.md` |
| `agile-v-control-matrix` | `agile-v-pipeline/references/control-matrix.md` |
| `discovery-analyst` | `requirement-architect/references/discovery.md` |
| `ux-spec-author` | `requirement-architect/references/ux-spec.md` |
| `agile-v-behavioral` | `build-agent/references/behavioral-guardrails.md` |
| `system-understanding-agent` | `agile-v-pipeline/references/brownfield/system-understanding.md` |
| `impact-analysis-agent` | `agile-v-pipeline/references/brownfield/impact-analysis.md` |
| `regression-selection-agent` | `agile-v-pipeline/references/brownfield/regression-selection.md` |
| `graph-traceability-agent` | `agile-v-pipeline/references/brownfield/graph-traceability.md` |
| `diff-evidence-agent` | `agile-v-pipeline/references/brownfield/diff-evidence.md` |
