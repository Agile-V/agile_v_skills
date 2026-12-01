# v0.2 workflow-conformance corpus

This directory contains the generated v0.2 workflow-conformance cases and
their manifest. Do not edit the cases by hand: change
`tools/build_workflow_bench.py` and regenerate with `python
tools/build_workflow_bench.py`.

## What a case contains

| Field | Meaning |
|---|---|
| `id` | Stable `AVB-WF*` case id |
| `category` | `workflow-requirements`, `workflow-plan`, `workflow-dod`, `workflow-trace`, `workflow-status`, `workflow-operations` or `workflow-evolve` |
| `operation` | Reference-semantic function to apply |
| `input` | Self-contained candidate records |
| `trusted` | Trusted data the operation may consume (for example the current subject digest) |
| `expected.status` | `admitted` or `rejected` |
| `expected.reason_codes` | Minimum reason codes a conforming evaluator must report for a rejection |
| `source_ref` | Repository fixture or schema the scenario derives from |

## Reproducibility

The manifest records the canonical SHA-256 of every case and a corpus digest.
`python tools/build_workflow_bench.py --check` fails on drift. The runner
scores a result set with the same metrics as v0.1; a missing result is not a
pass.

This corpus is a reference semantic test. It is not a live agent/platform
benchmark and publishes no production-quality claim.
