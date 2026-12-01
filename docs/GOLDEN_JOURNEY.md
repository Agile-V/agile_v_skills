# Agile V Golden Journey

> **Repository version:** see [`package.json`](../package.json) and the [releases page](https://github.com/Agile-V/agile_v_skills/releases)
> **Purpose:** Canonical evidence flow for a new feature or controlled change. Tailor rigor to `L0`-`L4`; do not skip required human or independent roles. The recommended default for an existing production software repository is the `production-software` route ([Workflow Route and Status](agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md)).

## Verification and Validation

| Activity | Question | Primary skill | Canonical result |
|---|---|---|---|
| Verification | Was the specified output built correctly against the approved baseline? | `red-team-verifier` | `.agile-v/VERIFICATION_SUMMARY.md`, `VER-XXXX`, test/eval evidence |
| Intended-use validation | Was the right system built for representative users, use, and operational conditions? | `validation-agent` | `VALIDATION_PLAN.md`, `VALIDATION_PROTOCOL.md`, `VALIDATION_REPORT.md` |

A verification pass does not establish intended-use validation. Validation is required only when the intended-use and risk context call for it, but it cannot replace failed verification.

## Canonical Flow

| Step | Activity | Evidence and stop condition |
|---|---|---|
| 1 | **Classify risk and scope.** Record delivery level `L0`-`L4`, affected configuration, uncertainty, controls, owner, and residual-risk authority. | `.agile-v/RISK_REGISTER.md`; unresolved scope, critical residual risk, or unknown authority blocks progress. |
| 2 | **Persist the scoped draft.** Convert source intent into atomic requirements with a document-level objective, in-scope work, explicit non-goals, acceptance and negative acceptance, and typed source lineage. | `.agile-v/REQUIREMENTS.md` in `draft_persisted`; use `REQUIREMENTS` v2 for a new scoped baseline. For a production change, draft `OPERATIONAL_ACCEPTANCE` with this revision (`observability-planner` with `release-manager`) so it is part of the Gate 1 package. Chat text is not synthesis input. |
| 3 | **Record independent findings.** `logic-gatekeeper` challenges ambiguity, conflicts, constraints, scope/non-goals and testability without editing the draft. | Durable `FND-XXXX` findings; unresolved blocking findings return to the architect. |
| 4 | **Obtain Gate 1 approval.** The architect resolves or rejects each finding with rationale; an authorized human reviews the revision, scope and findings. | Approval in `.agile-v/APPROVALS.md`; rejection returns to revision, not build. |
| 5 | **Freeze the baseline.** Capture the approved revision and register it. | Immutable baseline plus `.agile-v/ARTIFACT_INDEX.yaml`; only this baseline is synthesis input. |
| 6 | **Plan the execution DAG and confirm operational acceptance.** Decompose into bounded tasks with dependency order, write scope, resources, expected evidence and budgets; confirm that the signal, threshold, owner, observation window, rollout and rollback drafted with the requirement revision still match the frozen baseline. `test-designer` authors the Definition of Done policy with `agile-v-pipeline`; it is fixed before build and outside the Build Agent's write scope. | `EXECUTION_PLAN` with no cycle, orphan, overlapping parallel write or missing lineage; `DEFINITION_OF_DONE` policy; `OPERATIONAL_ACCEPTANCE` (drafted before Gate 1) for a production change. |
| 7 | **Build and design tests independently.** Test design starts at build, in parallel with implementation. Build artifacts implement the baseline; Test Designer derives tests from the baseline without reading implementation. The Build Agent executes the Definition of Done policy and records the result; it never edits or relaxes the policy. Establish a green baseline, prove the intentional red separately, then re-run the affected checks. | `ART-XXXX -> implements -> REQ-XXXX@revision`; `TC-XXXX -> verifies -> REQ-XXXX@revision`; `DEFINITION_OF_DONE_RESULT` with exact subject digests. |
| 8 | **Verify independently.** Red Team executes tests, challenges artifacts, runs triggered review lenses, records `VER-XXXX` findings, and requires re-verification after fixes. Requirement changes go through a change request and a new Gate 1 baseline. | `.agile-v/VERIFICATION_SUMMARY.md`; unresolved verification failures block Gate 2. Validate trace stage `gate_2` before the gate. |
| 9 | **Run the Eval Gate.** Execute required offline/online suites against policy thresholds. | `.agile-v/EVAL_RESULTS.md`; status must be `PASS` or an authorized `WAIVED`, and the `EvalGate` block belongs in `VERIFICATION_SUMMARY.md`. |
| 10 | **Perform intended-use validation when required.** Use representative users, environments, configurations, and data; reconcile anomalies and residual risk. | `VALIDATION_REPORT.md`; insufficiently representative evidence cannot support intended-use acceptance. |
| 11 | **Complete AI influence evidence.** For material AI influence, record model/runtime identity, loaded skills, tools, context sources, affected artifacts, hashes, tests, and evidence locators without secrets or hidden reasoning. | `.agile-v/aibom/<task-id>/AI_RUN_MANIFEST.yaml` linked to the evidence bundle; apply approved policy before using the preview `agile-v-aibom` skill. |
| 12 | **Obtain Gate 2 and release.** Present verification, applicable validation, Eval Gate, control conformance, trace coverage, open anomalies, rollback, operational acceptance and residual-risk evidence to the authorized human. | Gate 2 approval is durable; `release-manager` then executes the approved rollout/rollback plan in parallel with `observability-planner`, whose monitoring is live before rollout. Recheck the exact payload, policy, risk and single-use authority at the effect boundary. No autonomous production release. |
| 13 | **Operate and Evolve.** Observe the released requirement, handle incidents, and run a lightweight cycle review. Improvement candidates that change controls follow governance conversion into a future baseline. | Expected signals, observed readings, incidents and corrective actions are linked; `CYCLE_REVIEW` records delivery facts, owners, due dates and missing data. A pending observation is not passing. |

The normative state transitions and typed edges are defined in [Canonical Lifecycle Contract](agile-v-runtime/03_CANONICAL_LIFECYCLE_CONTRACT.md); minimum rigor by level is defined in [Risk Classification](agile-v-runtime/04_RISK_CLASSIFICATION.md).

## Executable fixture map

The [`examples/golden-journey/`](../examples/golden-journey/README.md) manifest maps the path to 18 concrete, schema-validated fixtures, including the scoped requirements envelope, execution plan, workflow status, Definition of Done policy/result, operational acceptance and cycle review. `tests/test_golden_journey.py` re-validates all of them. [`examples/negative/`](../examples/negative/README.md) demonstrates the corresponding rejection paths (stale evidence, self-approval, expired approval, policy drift, verifier contamination, an Evolve goalpost change, and others), each backed by an executable test in `tests/test_issue42_trust_closure.py`.
