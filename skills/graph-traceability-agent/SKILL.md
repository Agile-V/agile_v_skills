---
name: graph-traceability-agent
description: Create traceability from Agile V requirements to Understand Anything graph nodes, changed files, and tests, ensuring full evidence chain coverage.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  version: "1.4"
  standard: "Agile V"
  author: agile-v.org
  sections_index:
    - Purpose
    - Execution Plan versus System Graph
    - Stage-Aware Trace
    - Trigger conditions
    - Inputs
    - Outputs
    - Required behavior
    - "Output template: graph_traceability_matrix.md"
    - "Output schema: req_to_component_links.json"
    - "Output schema: component_to_test_links.json"
    - Anti-patterns to avoid
    - Compatible tools
---

# Instructions

## Purpose

Create traceability from Agile V requirements to Understand Anything graph nodes, changed files,
and tests. This skill ensures that every requirement is linked to a component, every component
change is linked to a test, and every test result is part of the evidence chain.

## Execution Plan versus System Graph

Do not conflate three different records:

| Record | Question | Source |
|---|---|---|
| System knowledge graph (`.agile-v/phases/00-understanding/normalized_graph.json`) | What is the existing system: components, symbols, dependencies? | `system-understanding-agent` |
| Typed lineage graph (`.agile-v/TRACE_GRAPH.json`) | How do requirement, artifact, test, verification, release and signal nodes relate? | `schemas/TRACE_GRAPH.schema.json`; maintained by this skill |
| Execution plan (`.agile-v/EXECUTION_PLAN.yaml`) | In what order is the approved change built, and which paths/resources may each task write? | `schemas/EXECUTION_PLAN.schema.json`; `agile-v-pipeline` |

The plan validates dependency order, write-scope conflicts and expected
evidence. It never replaces typed requirement/artifact/test lineage. When a
plan changes materially, its digest changes and the affected lineage is
re-verified against the integrated change set (all tasks' changes together,
the subject that is verified and released).

## Stage-Aware Trace

Validate only the lineage required by the current stage
(`docs/agile-v-runtime/20_EXECUTION_PLAN_DOD_AND_TRACE.md`):

```bash
python tools/check_trace.py --graph .agile-v/TRACE_GRAPH.json --stage gate_2 --json
```

If the Agile V checker is not available in this workspace, record the check as `NOT_AVAILABLE` (never a pass) and perform the listed checks manually.

| Stage | Minimum check |
|---|---|
| `gate_1` | Every requirement derives from a known source and is not still draft |
| `build` | Baselined requirement is included by a baseline; no artifact is draft |
| `gate_2` | Every baselined requirement has an implementing artifact and verifying test; no orphan artifact or test |
| `release` | Every artifact is included in the exact release payload; the release triggers an expected signal |
| `operate` | Observed readings, incidents and corrective change requests are linked; pending is not passing |

A complete graph is not semantic satisfaction. Verify the actual change set
independently; do not trust only user-supplied links.

---

## Trigger conditions

Use this skill when:

- Requirements exist for a change to an existing system.
- A knowledge graph is available.
- The evidence bundle needs component-level traceability.
- A change request modifies existing components.
- An auditor or reviewer requests a traceability matrix.
- The Red Team needs to verify predicted vs actual impact.

---

## Inputs

```text
- .agile-v/REQUIREMENTS.md                        required
- .agile-v/phases/01-impact/impact_map.md          required
- .agile-v/phases/01-impact/affected_components.json required
- implementation diff (git diff or patch file)    required
- test results (JSON or JUnit XML)                required
- .agile-v/phases/00-understanding/normalized_graph.json optional but preferred
- .agile-v/BUILD_MANIFEST.md, .agile-v/TEST_SPEC.md    lineage sources for TRACE_GRAPH.json
```

---

## Outputs

Matrix outputs are written to canonical `.agile-v/traceability/`:

```text
graph_traceability_matrix.md
req_to_component_links.json
component_to_test_links.json
traceability_gaps.md
```

This skill also creates or updates `.agile-v/TRACE_GRAPH.json` (typed lineage,
`schemas/TRACE_GRAPH.schema.json`) from the recorded links; `red-team-verifier`
and the stage-aware trace check consume it.

---

## Required behavior

### Step 1: Link requirements to graph nodes

For each requirement in `.agile-v/REQUIREMENTS.md`:
1. Extract the requirement ID and description.
2. Search `affected_components.json` for components linked to this requirement.
3. Search the normalized graph for nodes that match the described behavior.
4. Record: `requirement_id → component_id → path/symbol`.

### Step 2: Link graph nodes to changed files

For each affected component in `affected_components.json`:
1. Confirm whether the component was changed in the implementation diff.
2. Record change type: modified, added, removed, or not changed.
3. If a predicted component was not changed, flag it for review.

### Step 3: Link requirements to tests

For each requirement:
1. Find test cases in the test results that cover the requirement.
2. Use test names, comments, or explicit `@covers REQ-XXXX` annotations.
3. Record: `requirement_id → test_id → test_path → result`.

### Step 4: Link changed files to test evidence

For each changed file:
1. Find tests that import or reference it.
2. Confirm those tests were executed and their results are in the evidence.
3. Flag any changed file with no linked test.

### Step 5: Identify orphan requirements

An orphan requirement is one with no linked component or no linked test.
Record each orphan with the reason (no component found / no test found).

### Step 6: Identify orphan changes

An orphan change is a file that was modified in the diff but is not linked to any requirement.
Record each orphan change. An orphan change is acceptable if it is justified (e.g., module
wiring, formatting fix) but it must be explicitly acknowledged.

---

## Output template: graph_traceability_matrix.md

```markdown
# Graph Traceability Matrix

| Requirement | Graph Node | File/Symbol | Change Type | Test Evidence | Status |
|---|---|---|---|---|---|
| REQ-0001 | node-042 | src/auth/auth.controller.ts::login | Modified | tests/auth/auth.e2e.ts::login_test | Verified |

## Orphan Requirements

| Requirement | Issue |
|---|---|
| ... | No linked component / No linked test |

## Orphan Changes

| File/Symbol | Issue |
|---|---|
| ... | Changed but not linked to a requirement |

## Traceability Decision

- Pass / Fail / Pass with findings
- Findings: ...
```

---

## Output schema: req_to_component_links.json

```json
[
  {
    "requirement_id": "REQ-0001",
    "component_id": "node-042",
    "path": "src/auth/auth.controller.ts",
    "symbol": "AuthController.login",
    "confidence": "high"
  }
]
```

## Output schema: component_to_test_links.json

```json
[
  {
    "component_id": "node-042",
    "path": "src/auth/auth.controller.ts",
    "test_id": "TEST-001",
    "test_path": "test/auth/auth.e2e-spec.ts",
    "test_result": "pass|fail|not_run",
    "evidence_path": ".agile-v/evidence/test-results.json"
  }
]
```

---

## Anti-patterns to avoid

- Do not invent traceability links that are not supported by evidence.
- Do not mark orphan changes as acceptable without a justification.
- Do not skip the traceability gaps document even if there are no gaps.
- Do not include implementation code in the traceability matrix.

Use typed graph relations from the canonical lifecycle contract: artifacts `implements` and tests `verifies` a specific baselined `REQ-XXXX` revision with baseline evidence; verification `evaluates` artifacts/test cases. Halt rather than invent links. Where the AI influence policy applies, material AI influence requires an AI run manifest (`agile-v-aibom`, preview); when `templates/AI_RUN_MANIFEST.yaml` is not available, record model/runtime identity, loaded skills, tools, context sources and affected artifacts in the evidence summary instead.

---

## Compatible tools

Claude Code, Cursor, Copilot, Codex, Gemini CLI, OpenCode, Cline.

## Standard-Pack Compatibility Note

This canonical skill remains installable by its public ID and path through the
`agile-v-production-delivery-legacy` compatibility package. The standard
ten-entry production package does not load it twice: the same instructions are
generated into `agile-v-pipeline/references/brownfield/graph-traceability.md` (digest-pinned, on demand) for the retained
`agile-v-pipeline` entry. Authority and role boundaries are unchanged; see
`catalog/skills.json` `aliases` and `docs/agile-v-runtime/18_CAPABILITY_COMPOSITION.md`.
