# `.agile-v/` runtime templates (Phase 1 and 2)

Copy these files into your **project** `.agile-v/` directory and adjust `policy_version`, thresholds, and rules for your organization.


| Template                          | Target filename           | Purpose |
| --------------------------------- | ------------------------- | ------- |
| `POLICY.example.yaml`             | `POLICY.yaml`             | Tool-class allow/deny rules |
| `TRACE_LOG.example.md`            | `TRACE_LOG.md`            | Append-only trace spans |
| `EVAL_RESULTS.example.md`         | `EVAL_RESULTS.md`         | Eval runs and Gate 2 input |
| `CHECKPOINTS.example.md`          | `CHECKPOINTS.md`          | Durable HITL checkpoints |
| `CONTROL_MATRIX.example.yaml`     | `CONTROL_MATRIX.yaml`     | Operating control map for agentic execution, including bounded `repair_loops` |
| — (created at run time)           | `REPAIR_LEDGER.jsonl`     | Append-only repair-attempt journal named by `repair_loops.ledger`; tamper-evident only against protected anchors; no schema yet |
| `APPROVAL.v2.example.yaml`        | Structured approval record (no fixed filename) | Scoped, expiring Human Gate approval bound to exact artifact/policy digests; records authority ([`APPROVAL.v2.schema.json`](../../schemas/APPROVAL.v2.schema.json)) |
| `GATE_RECEIPT.example.yaml`       | Structured gate receipt (no fixed filename) | Decision basis for a gate transition; references approvals, never replaces them ([`GATE_RECEIPT.schema.json`](../../schemas/GATE_RECEIPT.schema.json)) |
| `REQUIREMENTS.v2.example.yaml`    | `REQUIREMENTS.yaml`       | Scoped requirements envelope (objective, in-scope, non-goals, negative acceptance); persisted alongside the human-readable canonical `REQUIREMENTS.md` |
| `EXECUTION_PLAN.example.yaml`     | `EXECUTION_PLAN.yaml`     | Typed task DAG with write scope, resources and expected evidence |
| `DEFINITION_OF_DONE.python.yaml`  | `DEFINITION_OF_DONE.yaml` | Python completion policy (pytest + coverage) |
| `DEFINITION_OF_DONE.js.yaml`      | `DEFINITION_OF_DONE.yaml` | JavaScript/TypeScript completion policy (test + build + lint) |
| `DEFINITION_OF_DONE_RESULT.example.yaml` | `DEFINITION_OF_DONE_RESULT.yaml` | Recorded command evidence with exact subject digests |
| `OPERATIONAL_ACCEPTANCE.example.yaml` | `OPERATIONAL_ACCEPTANCE.yaml` | Signal, threshold, owner, observation and rollback for a service |
| `CYCLE_REVIEW.example.yaml`       | `CYCLE_REVIEW.yaml`       | Evolve review with delivery facts, metrics, improvement and owner |
| `WORKFLOW_STATUS.example.json`    | `WORKFLOW_STATUS.json`    | Read-only status projection with blockers and next actions |
| `HUMAN_OVERSIGHT_CASE.example.yaml` | `HUMAN_OVERSIGHT_CASE_<task_id>.yaml` | Bainbridge-aware Human Oversight Case (claims, independence, surprises, recovery) |
| `SOP_BINDING.example.yaml`         | `SOP_BINDING.yaml`        | Bind controlled SOPs to Agile-V controls/gates |
| `QUALIFICATION_PLAN.example.yaml`  | `qualification/QUALIFICATION_PLAN.yaml`  | **[Draft]** GxP qualification plan and tailoring |
| `SYSTEM_DESCRIPTION.example.yaml`  | `qualification/SYSTEM_DESCRIPTION.yaml`  | **[Draft]** System context; standard/configured/custom functionality |
| `SYSTEM_BASELINE.example.yaml`     | `qualification/SYSTEM_BASELINE.yaml`     | **[Draft]** Controlled installation/configuration baseline (no secrets) |
| `QUALIFICATION_PROTOCOL.example.yaml` | `qualification/<STAGE>_PROTOCOL.yaml`  | **[Draft]** DQ/IQ/OQ/PQ protocol (approve before execution) |
| `QUALIFICATION_EXECUTION.example.yaml` | `qualification/<STAGE>_EXECUTION.yaml` | **[Draft]** Execution record; expected-vs-actual, preserves failures |
| `QUALIFICATION_DEVIATION.example.yaml` | `qualification/QUALIFICATION_DEVIATION.yaml` | **[Draft]** Qualification deviation and disposition |
| `QUALIFICATION_SUMMARY.example.yaml` | `qualification/QUALIFICATION_SUMMARY.yaml` | **[Draft]** Qualification summary; distinguishes tests/stage/intended-use/release |
| `REQUALIFICATION_ASSESSMENT.example.yaml` | `qualification/REQUALIFICATION_ASSESSMENT.yaml` | **[Draft]** Change-triggered requalification assessment |


Full schema definitions: [docs/agile-v-runtime/01_SCHEMAS.md](../../docs/agile-v-runtime/01_SCHEMAS.md). These are source templates in the skills repository; use the path to your checked-out skills repository when copying them into a consuming project.

Control matrix schema: [schemas/CONTROL_MATRIX.schema.json](../../schemas/CONTROL_MATRIX.schema.json) (the only copy; unknown top-level keys such as a misspelled `repair_loop` are rejected).

## Quick start: control matrix

```bash
mkdir -p .agile-v
cp <skills-repo>/templates/agile-v/CONTROL_MATRIX.example.yaml .agile-v/CONTROL_MATRIX.yaml
# Edit: owners, vendor/model, data class, tool rules, cost limits, rollback, status: active
```

## Quick start: production route

```bash
mkdir -p .agile-v
cp <skills-repo>/templates/agile-v/REQUIREMENTS.v2.example.yaml .agile-v/REQUIREMENTS.yaml
cp <skills-repo>/templates/agile-v/EXECUTION_PLAN.example.yaml .agile-v/EXECUTION_PLAN.yaml
cp <skills-repo>/templates/agile-v/DEFINITION_OF_DONE.python.yaml .agile-v/DEFINITION_OF_DONE.yaml
cp <skills-repo>/templates/agile-v/OPERATIONAL_ACCEPTANCE.example.yaml .agile-v/OPERATIONAL_ACCEPTANCE.yaml
cp <skills-repo>/templates/agile-v/CYCLE_REVIEW.example.yaml .agile-v/CYCLE_REVIEW.yaml
# Replace the illustrative values and digests, then run the checkers:
python <skills-repo>/tools/check_requirements.py --file .agile-v/REQUIREMENTS.yaml --json
python <skills-repo>/tools/check_execution_plan.py --file .agile-v/EXECUTION_PLAN.yaml --frontier --json
python <skills-repo>/tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml --json
python <skills-repo>/tools/check_workflow_records.py --kind operational --file .agile-v/OPERATIONAL_ACCEPTANCE.yaml --json
```

The result of these checks is evidence about the records, not runtime enforcement.
