# Execution Plans, Definition of Done and Stage-Aware Trace

**Contract version: 1.0.** Registry keys `execution_plan_contract`, `definition_of_done_contract` and their schemas.

> **Normative for the build/prove route.** This contract adds a typed task DAG,
> executable completion checks and stage-specific trace requirements. It does
> not replace the system knowledge graph, the Evidence Bundle v2 or the
> aggregate admission evaluator. A green command is never proof of all
> requirements, and a complete graph never proves semantic satisfaction.

Every rule below is implemented in `contracts/workflow.py` and exercised by
`tests/test_workflow_semantics_plan_dod_trace.py`. The checkers only evaluate
records; they enforce nothing at runtime. Malformed input (wrong types, `null`
fields, non-object entries) always produces a finding and never an exception.

## 1. Execution plan

Schema: [`schemas/EXECUTION_PLAN.schema.json`](../../schemas/EXECUTION_PLAN.schema.json).
Checker: `python tools/check_execution_plan.py --file .agile-v/EXECUTION_PLAN.yaml`.
Semantics: `contracts/workflow.py::execution_plan_findings`.

An execution plan is **not** the system knowledge graph. The graph describes
what the system is and how requirements, artifacts, tests and evidence relate.
The plan describes the order in which an approved change is executed.

```yaml
schema_version: "1.0"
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

1. **Record shape.** `schema_version` is `"1.0"`; `plan_id`, `task_id` and
   `baseline_ref` are present; `baseline_digest` and `policy_digest` are full
   SHA-256 digests; `nodes` is a non-empty array of objects.
2. **Unique, typed IDs.** `TASK-XXXX`; no duplicate IDs (the first declaration
   is used); no self-dependency; every dependency exists; `depends_on` is an
   array of task ID strings.
3. **Acyclic.** A cycle blocks scheduling. The checker reports the cycle path.
4. **Requirement lineage.** Every implementation task references at least one
   `REQ-XXXX@revision`. A supporting change with no functional requirement
   must carry an `authorization_ref` (for example a change request or an
   explicitly authorized maintenance objective).
5. **Conservative write scope.** Each entry is a repository-relative path or
   glob: no absolute path, `~`, drive letter, backslash or `..` segment, and
   not the whole tree (`.`). A wildcard in the **first** segment (`*`, `**`,
   `*.py`, `**/*.py`, `[ab]/x`) matches an unbounded tree and is rejected;
   a glob below a named directory (`src/**`, `src/*.py`) is allowed. Scope is
   a claim a consuming runtime can enforce; it is not a permission.
6. **No unsafe parallelism.** Independent tasks may not have overlapping write
   paths or the same exclusive resource (migration ID, device, interface;
   `resources` entries match `^[A-Za-z][A-Za-z0-9_.:-]*$`). Overlap is allowed
   only when one task is a transitive dependency of the other. Overlap is
   conservative: a plain path is its own base (a directory covers everything
   below it), a glob's base is the directory before its first wildcard, and
   two entries overlap when one base is an ancestor of, or equal to, the
   other. So `docs` overlaps `docs/**`, `src` overlaps `src/*.py`, and
   `src/*.py` overlaps `src/*.md` (two globs are never proven disjoint).
7. **Expected evidence.** Each task declares a non-empty list of evidence
   strings. `test_execution` without `observed_test_outcome` is only a
   warning, because a process can exit zero while every assertion is skipped.
8. **Budget.** Optional `budget.attempts` is a positive integer; `minutes` and
   `tokens` are non-negative integers.
9. **Digest stability.** The plan digest is canonical JSON SHA-256
   (`execution_plan_digest`). A material plan change creates a new digest and
   re-enters the lifecycle; completion requires admitted evidence, not a
   commit trailer or agent text.
10. **Frontier.** `execution_plan_frontier(plan, completed)` returns the tasks
    whose dependencies are complete. A malformed node is never schedulable. A
    driver must not treat a blocked task as a successful skipped task.

Finding codes: `PLAN_FIELD_TYPE`, `PLAN_SCHEMA_VERSION`, `PLAN_FIELD_MISSING`,
`PLAN_DIGEST_INVALID`, `PLAN_NODES_MISSING`, `PLAN_NODE_TYPE`,
`PLAN_NODE_ID_INVALID`, `DUPLICATE_TASK_ID`, `DEPENDENCY_TYPE`,
`SELF_DEPENDENCY`, `DEPENDENCY_MISSING`, `TASK_CYCLE`,
`REQUIREMENT_LINEAGE_MISSING`, `REQUIREMENT_REF_INVALID`,
`WRITE_SCOPE_MISSING`, `WRITE_SCOPE_INVALID`, `WRITE_SCOPE_OVERLAP`,
`RESOURCE_TYPE`, `RESOURCE_INVALID`, `RESOURCE_CONFLICT`,
`EXPECTED_EVIDENCE_MISSING`, `TEST_OUTCOME_MISSING` (warning), `BUDGET_TYPE`,
`BUDGET_INVALID`.

## 2. Definition of Done

Schemas:
[`DEFINITION_OF_DONE.schema.json`](../../schemas/DEFINITION_OF_DONE.schema.json)
and
[`DEFINITION_OF_DONE_RESULT.schema.json`](../../schemas/DEFINITION_OF_DONE_RESULT.schema.json).
Semantics: `contracts/workflow.py::dod_policy_findings` and `dod_result_findings`.

Checker:

```bash
python tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml
python tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml \
  --result .agile-v/DEFINITION_OF_DONE_RESULT.yaml --subject-digest sha256:...
```

**Ownership.** `test-designer` authors the policy with `agile-v-pipeline` at
plan time (template `owner_role: test-designer`). It is fixed before build and
lies outside the Build Agent's write scope. The Build Agent executes it and
records the result; it never creates, edits or relaxes the policy. A policy
change goes through a plan revision. The DoD rules text is owned by
`agile-v-quality-gates`.

A policy declares the checks. A result record declares what actually
happened. The policy is not a generic checklist: it must name an executable
subject.

| Policy field | Meaning |
|---|---|
| `kind` | `command`, `inspection`, `measurement` or `manual` |
| `category` | `test`, `build`, `security`, `quality`, `operational`, `inspection`, `measurement` |
| `command.argv` | Required for `kind: command`; argument array, never a shell string; `shell: true` is rejected |
| `command.cwd` | Relative working directory inside the workspace (`.` allowed); no absolute path, `..` segment or wildcard |
| `selector` | Explicit, non-empty test selector |
| `expected.exit_code` | Expected process result; defaults to `0` for a command check |
| `expected.min_executed` | Required for a test check, at least 1; prevents a zero-test pass |
| `expected.max_failed` | Tolerated failed tests; defaults to `0` when a result reports `failed_tests` |
| `thresholds` | Metric, operator (`ge`, `gt`, `le`, `lt`, `eq`, `neq`), numeric value and optional `unit`; at least one for a measurement check |
| `required_for` | Risk levels for which the check is mandatory; defaults to all levels |
| `produces` | Evidence properties the check is intended to establish |
| `allow_write_scope` | Paths the command may modify while running; normalised like an execution-plan write scope (rule 1.5) |

Policy rules:

- A `category: test` check must be `kind: command` with a selector and
  `expected.min_executed >= 1`. A manual or inspection step cannot count
  executed tests (also expressed in the schema with `if`/`then`).
- A `kind: measurement` check has at least one threshold; an unchecked
  measurement cannot pass.
- At least one test command or measurement check must be **required at the
  policy's `risk_level`**; a build-only DoD cannot prove behavior.
- The policy has `schema_version: "1.0"`, `policy_id`, `baseline_ref`,
  `owner_role`, a `risk_level` of `L0`-`L4` and a non-empty `checks` array.
  Check IDs are `DOD-XXXX` and unique; every check has a description; kind,
  category, `required_for`, `expected` and threshold fields have the
  documented types.

Result rules:

- The result is bound to its policy: `policy_id`, `baseline_ref` and (when the
  policy names one) `task_id` must equal the policy's values.
- The current subject defaults to the result's own `subject_digest`. When a
  current subject is given and the result's `subject_digest` differs, the
  result is **stale**. Per check, `subject_digest_before !=
  subject_digest_after` means the subject changed during execution; a check
  whose before and after digests both differ from the current subject is
  stale.
- Only checks whose `required_for` contains the policy's `risk_level` are
  required. A required check with no result is missing. Every required check
  whose status is not `pass` is an error: `fail` is a failed check, `skipped`
  or `error` is a check that was not executed. A check not required at this
  risk level that does not pass is a warning only.
- A `pass` with an exit code other than the expected one (default `0` for a
  command check) is a **false green**; a command pass with no recorded exit
  code is unknown, not green.
- A `pass` with `executed_tests < min_executed`, or with no count, is a
  **zero-test pass**. Any `skipped_tests` on a pass is an incomplete
  selection.
- A `pass` with `failed_tests` above `expected.max_failed` (default `0`) is a
  false green; a missing `failed_tests` while `max_failed` is declared is
  unknown, not zero.
- Every declared threshold must be applied; a missing measurement is not a
  default pass. A threshold that declares a `unit` needs a measurement with
  the same unit. A measurement name recorded twice is rejected (no "last value
  wins"); measurements need a name and a numeric value.
- Every result carries an `evidence_ref`.
- A checker or tool that is not available is recorded as `status: error`
  with `notes: NOT_AVAILABLE`, never as a pass.
- If the policy itself is invalid, result evaluation returns a single
  `DOD_POLICY_INVALID` finding with the error count; run the policy check for
  the details.
- A contradictory admissible result stays unresolved. "Latest green wins" is
  not an admission rule.

Policy finding codes: `DOD_FIELD_TYPE`, `DOD_SCHEMA_VERSION`,
`DOD_FIELD_MISSING`, `DOD_RISK_INVALID`, `DOD_CHECKS_MISSING`,
`DOD_CHECK_TYPE`, `DOD_CHECK_ID_INVALID`, `DOD_CHECK_DUPLICATE`,
`DOD_CHECK_KIND_INVALID`, `DOD_CHECK_CATEGORY_INVALID`, `DOD_COMMAND_MISSING`,
`DOD_COMMAND_ARG_INVALID`, `DOD_SHELL_DISALLOWED`, `DOD_CWD_INVALID`,
`DOD_WRITE_SCOPE_TYPE`, `DOD_WRITE_SCOPE_INVALID`, `DOD_EXPECTED_TYPE`,
`DOD_TEST_KIND_INVALID`, `DOD_TEST_SELECTOR_MISSING`,
`DOD_MIN_EXECUTED_MISSING`, `DOD_ZERO_TEST_ALLOWED`, `DOD_THRESHOLD_TYPE`,
`DOD_THRESHOLD_INVALID`, `DOD_THRESHOLD_METRIC`, `DOD_THRESHOLD_OPERATOR`,
`DOD_THRESHOLD_VALUE`, `DOD_MEASUREMENT_THRESHOLD_MISSING`,
`DOD_REQUIRED_FOR_INVALID`, `DOD_DESCRIPTION_MISSING`,
`DOD_NO_BEHAVIORAL_CHECK`.

Result finding codes: `DOD_POLICY_INVALID`, `DOD_RESULT_TYPE`,
`DOD_POLICY_MISMATCH`, `BASELINE_MISMATCH`, `TASK_MISMATCH`,
`DOD_SUBJECT_MISSING`, `STALE_RESULT`, `SUBJECT_CHANGED`,
`DOD_RESULTS_MISSING`, `DOD_UNKNOWN_CHECK`, `DOD_DUPLICATE_RESULT`,
`DOD_RESULT_STATUS`, `UNKNOWN_EXIT_CODE`, `FALSE_GREEN`, `UNKNOWN_TEST_COUNT`,
`TEST_ZERO`, `UNKNOWN_FAILED_COUNT`, `TEST_FAILURES_EXCEEDED`,
`TEST_SELECTION_INCOMPLETE`, `DOD_MEASUREMENT_TYPE`,
`DOD_MEASUREMENT_DUPLICATE`, `THRESHOLD_NOT_APPLIED`,
`THRESHOLD_UNIT_MISMATCH`, `THRESHOLD_OPERATOR_INVALID`, `THRESHOLD_FAILED`,
`CHECK_FAILED`, `REQUIRED_CHECK_NOT_EXECUTED`, `OPTIONAL_CHECK_NOT_PASSED`
(warning), `EVIDENCE_MISSING`, `MISSING_CHECK`.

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
expected failure explicitly. This is process guidance; the checker sees only
the recorded results.

### 2.2 Default command profiles

| Domain | Minimum policy |
|---|---|
| Python | `pytest` (or the project runner) with explicit selectors, coverage or property thresholds where material |
| JavaScript/TypeScript | The project test runner plus lint/type/build checks; no fabricated commands for absent tools |
| Firmware | Target build plus simulator/HIL checks selected by risk; exact image digest |
| PCB | ERC/DRC plus required semantic/electrical review; exact fabrication archive |

Templates: `templates/agile-v/DEFINITION_OF_DONE.python.yaml`,
`DEFINITION_OF_DONE.js.yaml` and `DEFINITION_OF_DONE_RESULT.example.yaml`.
A command that no tool provides is not evidence. Record `NOT_AVAILABLE`
(status `error`) and escalate rather than inventing a command.

### 2.3 Relationship to evidence admission

The result record is an evidence source, not an admission decision. It must be
bound to the exact subject and admitted through the existing Evidence Bundle
v2 / adapter profile route. The approved artifact cannot change after evidence
collection without revalidation. Test result integrity does not prove test
sufficiency.

## 3. Stage-aware trace validation

Schema: [`schemas/TRACE_GRAPH.schema.json`](../../schemas/TRACE_GRAPH.schema.json).
Checker: `python tools/check_trace.py --graph .agile-v/TRACE_GRAPH.json --stage gate_2`.
Semantics: `contracts/workflow.py::trace_graph_findings`.

The existing node and edge types are reused. No parallel `AC -> T -> commit`
naming system is introduced: acceptance criteria map to `REQ`, commits map to
`ART`, and verification records map to `VER`.

Integrity rules (checked at every stage):

- Nodes are objects with a string `id`; edges are objects with string
  `source`, `target` and `relation`. Node IDs are unique (the first
  declaration is used). Node `type` and edge `relation` are names from the
  schema enums.
- Every edge endpoint is a declared node.
- Edge endpoint types:

  | Relation | Source type | Target type |
  |---|---|---|
  | `derived_from` | any | `source`, `goal`, `observation`, `threat`, `law` (not a requirement chain) |
  | `includes` | `baseline` or `release` | any |
  | `included_in` | any | `release` |
  | `triggers` | any | `signal` |
  | `implements` | `artifact` | `requirement` |
  | `verifies` | `test_case` | `requirement` |
  | `evaluates` | `verification` | `artifact`, `test_case` |
  | `evaluates_change_to` | `change_request` | `requirement`, `artifact` |

- An `implements` or `verifies` edge names the target requirement's exact
  `requirement_revision` and `baseline_id`.
- An edge that fails a type or revision rule is reported and never satisfies
  a stage requirement.

| Stage | Required checks |
|---|---|
| `gate_1` | Every requirement derives from a known source, goal, observation, threat or law; no requirement is still a draft in the Gate 1 package |
| `build` | At least one baselined requirement (state `baselined` with a `baseline_id`); each is included by a `baseline` node; no artifact is still draft |
| `gate_2` | At least one baselined requirement; each has an `artifact implements` edge and a `test_case verifies` edge; no orphan artifact or orphan test (lineage to a draft or unbaselined requirement does not count); every verification evaluates an artifact or test case; an artifact without an `evidenced_by` edge is a warning |
| `release` | A release node exists; every artifact is `included_in` a release or `includes`-ed by a release; every release triggers at least one expected signal |
| `operate` | Every release triggers a signal; a signal without an `evidenced_by` reading is pending (warning), not passing; every incident `identifies` a change request or finding; every change request `evaluates_change_to` a requirement or artifact |

Rules:

- Reverse traversal finds unrequested code (orphan artifacts) and orphan
  tests in the supplied graph. The checker only sees that graph: compare the
  actual change set independently (for example with `diff-evidence-agent`),
  not only from user-supplied links.
- A documentation or infrastructure artifact may be traced to an authorized
  maintenance objective instead of an invented functional requirement: an
  artifact with a `satisfies` edge to a `change_request` in state `approved`
  or `baselined` is not an orphan.
- Only the gaps required by the requested stage are reported.
- A complete graph is not semantic satisfaction. A green test graph is not
  intended-use validation, and production observation does not waive a failed
  verification.

Finding codes: `TRACE_STAGE_INVALID`, `TRACE_RECORD_INVALID`,
`TRACE_NODES_MISSING`, `TRACE_DUPLICATE_NODE_ID`, `TRACE_NODE_TYPE_INVALID`,
`TRACE_RELATION_INVALID`, `TRACE_ENDPOINT_MISSING`, `TRACE_EDGE_TYPE_INVALID`,
`TRACE_REVISION_MISMATCH`, `REQUIREMENT_SOURCE_MISSING`,
`REQUIREMENT_STILL_DRAFT`, `BASELINE_MISSING`, `BASELINE_INCLUSION_MISSING`,
`BUILD_ARTIFACT_NOT_FINAL`, `REQUIREMENT_NOT_IMPLEMENTED`,
`REQUIREMENT_NOT_TESTED`, `ORPHAN_ARTIFACT`, `ORPHAN_TEST`,
`VERIFICATION_NOT_BOUND`, `ARTIFACT_EVIDENCE_MISSING` (warning),
`RELEASE_NODE_MISSING`, `RELEASE_PAYLOAD_INCOMPLETE`,
`RELEASE_SIGNAL_MISSING`, `OBSERVATION_MISSING`, `SIGNAL_READING_PENDING`
(warning), `INCIDENT_UNTRACED`, `CHANGE_REQUEST_UNTRACED`.

## 4. Commands and limits

```bash
python tools/check_execution_plan.py --file .agile-v/EXECUTION_PLAN.yaml --frontier --json
python tools/check_definition_of_done.py --policy .agile-v/DEFINITION_OF_DONE.yaml \
  --result .agile-v/DEFINITION_OF_DONE_RESULT.yaml --subject-digest sha256:... --json
python tools/check_trace.py --graph .agile-v/TRACE_GRAPH.json --stage release --json
```

These checkers validate records. They do not execute a command, schedule a
task, merge code, deploy, flash or fabricate. A runtime that does any of those
must recheck scope, authority, policy and the exact subject at the action
boundary. If the Agile V checker is not available in a workspace, record the
check as `NOT_AVAILABLE` (never a pass) and perform the listed checks manually.
