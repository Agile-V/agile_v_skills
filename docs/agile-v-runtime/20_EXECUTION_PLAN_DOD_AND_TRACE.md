# Execution Plans, Definition of Done and Stage-Aware Trace

**Contract version: 1.0.** Registry keys `execution_plan_contract`, `definition_of_done_contract` and their schemas.

> **Normative for the build/prove route.** This contract adds a typed task DAG,
> executable completion checks and stage-specific trace requirements. It does
> not replace the system knowledge graph, the Evidence Bundle v2 or the
> aggregate admission evaluator. A green command is never proof of all
> requirements, and a complete graph never proves semantic satisfaction.

## 1. Execution plan

Schema: [`schemas/EXECUTION_PLAN.schema.json`](../../schemas/EXECUTION_PLAN.schema.json).
Checker: `python tools/check_execution_plan.py --file plan.yaml`.
Semantics: `contracts/workflow.py::execution_plan_findings`.

An execution plan is **not** the system knowledge graph. The graph describes
what the system is and how requirements, artifacts, tests and evidence relate.
The plan describes the order in which an approved change is executed.

```yaml
plan_id: PLAN-0042
task_id: AAV-0042
baseline_ref: BASELINE-0042
baseline_digest: sha256:...
policy_digest: sha256:...
nodes:
  - id: TASK-1
    requirements: [REQ-0042@2]
    depends_on: []
    write_scope: [src/slug.py]
    expected_evidence: [test_execution, observed_test_outcome]
  - id: TASK-2
    kind: supporting_change
    requirements: []
    authorization_ref: CR-0042
    depends_on: [TASK-1]
    write_scope: [docs/changes.md]
    expected_evidence: [inspection]
```

Rules:

1. **Unique, typed IDs.** `TASK-XXXX`; no duplicate IDs; no self-dependency;
   every dependency exists.
2. **Acyclic.** A cycle blocks scheduling. The checker reports the cycle path.
3. **Requirement lineage.** Every implementation task references at least one
   `REQ-XXXX@revision`. A supporting change with no functional requirement
   must carry an authorized `authorization_ref` (for example a change request
   or an explicitly authorized maintenance objective).
4. **Conservative write scope.** Relative paths only; no absolute paths, `..`
   escapes, drive letters or ambiguous whole-tree globs. Scope is a claim the
   runtime can enforce; it is not a permission.
5. **No unsafe parallelism.** Independent tasks may not have overlapping write
   paths or the same exclusive resource (migration ID, device, interface).
   Overlap is allowed only when one task is a transitive dependency of the
   other.
6. **Expected evidence.** Each task declares what will prove completion.
   `test_execution` without an observed outcome is only a warning, because a
   process can exit zero while every assertion is skipped.
7. **Digest stability.** The plan digest is canonical JSON SHA-256. A material
   plan change creates a new digest and re-enters the lifecycle; completion
   requires admitted evidence, not a commit trailer or agent text.
8. **Frontier.** `execution_plan_frontier(plan, completed)` returns the tasks
   whose dependencies are complete. A driver must not treat a blocked task as
   a successful skipped task.

## 2. Definition of Done

Schemas:
[`DEFINITION_OF_DONE.schema.json`](../../schemas/DEFINITION_OF_DONE.schema.json)
and
[`DEFINITION_OF_DONE_RESULT.schema.json`](../../schemas/DEFINITION_OF_DONE_RESULT.schema.json).

Checker:

```bash
python tools/check_definition_of_done.py --policy DOD.yaml
python tools/check_definition_of_done.py --policy DOD.yaml --result DOD_RESULT.yaml \
  --subject-digest sha256:...
```

A profile policy declares the checks. A result record declares what actually
happened. The policy is not a generic checklist: it must name an executable
subject.

| Policy field | Meaning |
|---|---|
| `kind` | `command`, `inspection`, `measurement` or `manual` |
| `category` | `test`, `build`, `security`, `quality`, `operational`, `inspection`, `measurement` |
| `command.argv` | Argument array, never a shell string; `shell: true` is rejected |
| `selector` | Explicit test selector; a pass with zero executed tests is rejected |
| `expected.exit_code` | Expected process result |
| `expected.min_executed` | At least 1; prevents a zero-test pass |
| `thresholds` | Metric, operator and numeric value; measurements must be present and applied |
| `required_for` | Risk levels for which the check is mandatory |
| `produces` | Evidence properties the check is intended to establish |
| `allow_write_scope` | Paths the command may modify while running |

Result rules:

- A `pass` with a non-zero exit code is a **false green**.
- `executed_tests < min_executed` or a missing count is a **zero-test pass**.
- A skipped required check is not a pass.
- `subject_digest_before != subject_digest_after` means the subject changed
  during execution.
- A result whose subject does not match the current subject is **stale**.
- Every declared threshold must be applied; a missing measurement is not a
  default pass.
- A contradictory admissible result stays unresolved. "Latest green wins" is
  not an admission rule.

### 2.1 Green baseline versus intentionally red acceptance

Keep the two subjects distinct:

1. Establish a **green baseline** on the unchanged base commit and preserve
   that evidence.
2. Author the new acceptance test independently from the approved
   requirement.
3. Demonstrate an **intentional failure** on an isolated test subject or
   immutable patch against the base. Prefer a behavioral assertion failure
   over an import or syntax error.
4. Implement the change inside the approved write scope.
5. Re-run the affected checks after the final change. Refactoring must
   preserve test contracts and stay inside approved scope.

Do not make the pre-implementation green baseline fail merely because the new
acceptance test was added too early. Separate the subjects and prove the
expected failure explicitly.

### 2.2 Default command profiles

| Domain | Minimum policy |
|---|---|
| Python | `pytest` (or the project runner) with explicit selectors, coverage or property thresholds where material |
| JavaScript/TypeScript | The project test runner plus lint/type/build checks; no fabricated commands for absent tools |
| Firmware | Target build plus simulator/HIL checks selected by risk; exact image digest |
| PCB | ERC/DRC plus required semantic/electrical review; exact fabrication archive |

A command that no tool provides is not evidence. Record `NOT_AVAILABLE` and
escalate rather than inventing a command.

### 2.3 Relationship to evidence admission

The result record is an evidence source, not an admission decision. It must be
bound to the exact subject and admitted through the existing Evidence Bundle
v2 / adapter profile route. The approved artifact cannot change after evidence
collection without revalidation. Test result integrity does not prove test
sufficiency.

## 3. Stage-aware trace validation

Schema: [`schemas/TRACE_GRAPH.schema.json`](../../schemas/TRACE_GRAPH.schema.json).
Checker: `python tools/check_trace.py --graph graph.json --stage gate_2`.
Semantics: `contracts/workflow.py::trace_graph_findings`.

The existing node and edge types are reused. No parallel `AC -> T -> commit`
naming system is introduced: acceptance criteria map to `REQ`, commits map to
`ART`, and verification records map to `VER`.

| Stage | Required checks |
|---|---|
| `gate_1` | Every requirement derives from a known source, goal, observation, threat or law; no requirement is still a draft in the Gate 1 package |
| `build` | A baselined requirement is included by a baseline node; no artifact is still draft |
| `gate_2` | Every baselined requirement has an `artifact implements` edge and a `test_case verifies` edge; no orphan artifact or orphan test; every verification evaluates an artifact or test case |
| `release` | Every artifact is included in a release payload; every release triggers at least one expected signal |
| `operate` | Every release has a signal; a signal without an observation is pending (warning), not passing; every incident identifies a change request or finding; every change request evaluates a change to a requirement or artifact |

Rules:

- Check referential integrity, unique node IDs, revision/baseline agreement
  for `implements` and `verifies`, and required evidence locators.
- Reverse traversal must find unrequested code and orphan tests. The actual
  change set is verified independently, not only from user-supplied links.
- A documentation or infrastructure change may be traced to an authorized
  maintenance objective rather than inventing a functional requirement.
- Block only gaps required by the current stage, policy and risk.
- A complete graph is not semantic satisfaction. A green test graph is not
  intended-use validation, and production observation does not waive a failed
  verification.

## 4. Commands and limits

```bash
python tools/check_execution_plan.py --file plan.yaml --frontier --json
python tools/check_definition_of_done.py --policy DOD.yaml --result result.yaml --json
python tools/check_trace.py --graph graph.json --stage release --json
```

These checkers validate records. They do not execute a command, schedule a
task, merge code, deploy, flash or fabricate. A runtime that does any of those
must recheck scope, authority, policy and the exact subject at the action
boundary.
