---
name: agile-v-pipeline
description: Orchestration pipeline, wave execution, handoff protocols, and checkpoint types for the Agile V 5-stage workflow. Load when orchestrating multi-agent pipelines or managing stage transitions.
license: CC-BY-SA-4.0
metadata:
  version: "1.7"
  standard: "Agile V"
  author: agile-v.org
  sections_index: ["Pipeline", "Production Route", "Execution Plan", "Handoffs", "Wave Execution", "Status Projection", "Checkpoint Types"]
  adapted_from:
    - name: "Get Shit Done (GSD)"
      url: "https://github.com/gsd-build/get-shit-done"
      license: "MIT"
      copyright: "Copyright (c) 2025 Lex Christopherson"
      sections: "Orchestration Pipeline"
---

# Instructions

Orchestration pipeline for Agile V. Requires **agile-v-core** loaded first.

## Pipeline

```
Stage 1: draft_persisted -> Stage 2: independent_findings -> Stage 1: architect_revisions -> gate_1 -> approved -> baselined -> Stage 3: Synthesis (Build Agent || Test Designer) -> Stage 4: Verification -> [Human Gate 2] -> Stage 5: Acceptance
Compliance Auditor observes all stages.
```

## Production Route

For an existing production software repository, the default route is
`profiles/workflows/production-software.yaml` and the generated package
`agile-v-production-delivery`. The user-facing stages are `classify` ->
`specify` -> `plan` -> `build` -> `prove` -> `release` -> `operate` -> `evolve`.
The route is a presentation and installation convenience over the canonical
states above, never a new risk classification or waiver
(`docs/agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md`).

Draft the operations-planning slice with the requirement revision before the
baseline is frozen: signal, threshold, owner, observation window, rollout and
rollback path. Approval of that plan and authority to execute a deployment are
separate decisions.

## Execution Plan

Translate the baselined revision into a typed task plan before scheduling:

```bash
python tools/check_execution_plan.py --file .agile-v/EXECUTION_PLAN.yaml --frontier --json
```

- One `TASK-XXXX` per bounded work item; `requirements: [REQ-XXXX@revision]`;
  `depends_on`; conservative `write_scope`; exclusive `resources`;
  `expected_evidence`; optional `budget`.
- No cycles, no orphan tasks, no overlapping parallel writes or resources.
  Overlap is allowed only through a dependency.
- The plan digest is canonical; a material plan change re-enters the lifecycle.
- The execution plan is separate from the system knowledge graph. Do not
  confuse task order with requirement/artifact lineage.
- Completion requires admitted evidence, not a commit trailer or agent text.

## Status Projection

Report a read-only `WORKFLOW_STATUS` (`schemas/WORKFLOW_STATUS.schema.json`)
with stage, blocking reason codes, one to three next actions and an owner role.
`authority_granted` is always `false`. A stale approval, missing evidence or
unknown provider must appear as a blocker or `unknown`, never as ready. Without
a runtime, label the source `manual`/`unknown` and keep the projection advisory.

## Handoffs

1. Req Architect persists draft `.agile-v/REQUIREMENTS.md` -> Logic Gatekeeper reads without editing.
2. Gatekeeper records independent findings -> Req Architect revises -> Gate 1 (findings + revision evidence, Human approves).
3. Approval creates a baseline; Build Agent || Test Designer use only that baselined revision, with no shared context.
4. Build Manifest + Test Cases + Definition of Done results -> Red Team Verifier.
5. Verification Summary -> Gate 2; intended-use validation evidence, when required, remains separate.
6. Gate 2 -> Release Manager (exact payload, rollback rehearsal, operational acceptance) -> Observability Planner -> Cycle Review -> `agile-v-lifecycle` for the next baseline.

**Gate 2 prereqs (Phase 1):** `.agile-v/EVAL_RESULTS.md` + `.agile-v/VERIFICATION_SUMMARY.md` **EvalGate** line. **Gate pause (Phase 2):** append `.agile-v/CHECKPOINTS.md` (`PENDING` + `resume_token`); resume only with matching `.agile-v/APPROVALS.md` entry (see `agile-v-core`).

## Stage Failure Handling

If a stage fails (e.g., Logic Gatekeeper rejects requirements, Red Team finds CRITICAL issues), the pipeline **stops at that stage**. Do not proceed to the next stage.

| Failure | Action |
|---------|--------|
| Gate 1 rejected | Return to architect revisions; preserve rejected revision and findings |
| Build Agent HALT | Human resolves blocker; Build Agent resumes; do not skip to Stage 4 |
| Red Team FAIL | Return to Stage 3; Builder addresses findings; re-verify affected only |
| Gate 2 blocked | Do not proceed to Stage 5; resolve EVAL gate or get WAIVED approval |

Never advance to Stage 5 with open CRITICAL or MAJOR findings.

## Wave Execution

Dependency analysis -> Wave assignment (no-deps = Wave 1) -> Parallel within waves (fresh context each) -> Sequential across waves -> Prefer vertical slices (feature > layer).

## Checkpoint Types


| Type           | Action                 |
| -------------- | ---------------------- |
| Auto           | Proceed                |
| Human-Verify   | Confirm output         |
| Human-Decision | Choose alternative     |
| Human-Action   | Physical/external step |


All except Auto require Human Gate protocol.
