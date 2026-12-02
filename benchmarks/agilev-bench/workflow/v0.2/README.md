# v0.2 workflow-conformance corpus

This directory contains the generated v0.2 workflow-conformance cases and
their manifest. Do not edit the cases by hand: change
`tools/build_workflow_bench.py` and regenerate with `python
tools/build_workflow_bench.py`.

v0.2 is **frozen** from its first release (v3.11.0); any case change produces a
new corpus version. v0.1 is immutable.

## What a case contains

| Field | Meaning |
|---|---|
| `id` | Stable `AVB-WF<FAMILY>-NNN` case id; the family prefix is fixed by the category |
| `category` | `workflow-requirements`, `workflow-plan`, `workflow-dod`, `workflow-trace`, `workflow-status`, `workflow-operations`, `workflow-evolve`, `workflow-profiles`, `workflow-extensions` or `workflow-routing` |
| `operation` | Reference-semantic function to apply; each category allows only its own operations |
| `input` | Self-contained candidate records |
| `trusted` | Trusted data the operation may consume (current subject digest, current baseline, catalog subset, packaging profiles, extension entry files, routing metadata) |
| `tags` | `tamper`, `replay` or `injection` for adversarial cases |
| `expected.status` | `admitted`, `rejected` or `proposed` (routing) |
| `expected.reason_codes` | Minimum error-severity reason codes a conforming evaluator must report for a rejection |
| `expected.warning_codes` | Optional warning-severity diagnostics; informational, never part of agreement |
| `expected.output` | Operation output for `execution_plan_frontier` and `route_prompt` |
| `source_ref` | Repository fixture or schema the scenario derives from |

## Reproducibility

The manifest records the canonical SHA-256 of every case and a corpus digest.
`python tools/build_workflow_bench.py --check` fails on drift. Results follow
[`../result.schema.json`](../result.schema.json); the runner validates an
external result file against it before scoring, and a missing result is not a
pass.

This corpus is a reference semantic test. It is not a live agent/platform
benchmark and publishes no production-quality claim.
