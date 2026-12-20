---
name: agile-v-lifecycle
description: Multi-cycle iteration management, document versioning, change requests, re-entry points, archival, and impact analysis. Load when starting a new cycle (C2+), processing change requests, or managing cross-cycle traceability.
license: CC-BY-SA-4.0
metadata:
  version: "1.8"
  standard: "Agile V"
  author: agile-v.org
  sections_index: ["Cycle ID", "Document Versioning", "REQ Lifecycle States", "Change Requests", "Cycle Review (Evolve)", "Cycle Triggers", "Re-Entry Points", "Archival", "Impact Analysis (per agent)"]
---

# Instructions

Multi-cycle lifecycle management for Agile V. Requires **agile-v-core** loaded first.

## Cycle ID

`C1`, `C2`, ... -- recorded in STATE.md, propagated to all artifact IDs.

## Document Versioning

| Document | Rule | Example |
|---|---|---|
| `.agile-v/REQUIREMENTS.md` | Revision header + per-REQ lifecycle state | `<!-- Revision: C2 -->` |
| BUILD_MANIFEST.md | ART-XXXX.N suffix | ART-0001.2 |
| TEST_SPEC.md | TC origin cycle | TC-0001 [C1] |
| `.agile-v/VERIFICATION_SUMMARY.md` | One per cycle; prior archived | `VERIFICATION_SUMMARY_C1.md` |
| DECISION_LOG.md | Cycle-tagged entries | [C2] DECISION: ... |
| ATM.md | Partitioned by cycle | See compliance-auditor |

## REQ Lifecycle States

Use canonical states `draft_persisted -> independent_findings -> architect_revisions -> gate_1 -> approved -> baselined`; changes create a new revision in `architect_revisions`, while retirement uses `retired`. Record cycle and change class (`new`, `modified`, `unchanged`) separately. Legacy values require the migration mapping in the canonical lifecycle contract.

## Change Requests

Append-only in `.agile-v/CHANGE_LOG.md`. Format: `CR-XXXX` with Cycle, affected `REQ-XXXX` revision/baseline, change, rationale, ART/TC impact, requester, and approval status. Flow: Requirement Architect creates a new draft revision -> Logic Gatekeeper records findings without editing -> Requirement Architect resolves findings -> Human decides at Gate 1 -> approved revision is captured in a new immutable baseline. A CR is the only mechanism that may change the frozen verification baseline of an active cycle (`docs/agile-v-runtime/07_EVIDENCE_ADMISSION_CONTRACT.md`); Evolve findings from the current cycle propose CRs, they do not apply directly.

## Cycle Review (Evolve)

This section is the single owner of the cycle review rules. A completed
release or ordinary merge reaches a lightweight review, not an automatic
policy change:

- **Timing:** within five business days after the release's observation
  window closes; lean changes in a batch (ten changes or fourteen days);
  serious incidents immediately.
- **Capture:** trusted delivery facts with source, unknowns, significant
  failures, affected requirement/risk, root-cause hypothesis, improvement
  candidate, accountable owner, due date and evidence refs.
- **No goalposts:** the current task cannot weaken its own acceptance rules.
  A control, skill, tool or architecture change follows governance conversion
  (`proposed -> approved -> deployed -> validated`) and takes effect in a
  future baseline; the proposer is not the approver. Record `baseline_ref` (the
  baseline under review); a control change must name its `effective_baseline_ref`,
  which can never equal the baseline under review (doc 22 §4.3).
- **Honest absence:** `no_material_improvement: {proposed: false, rationale: ...}`
  is valid. Never fabricate a defect or a finding quota.
- **Metrics:** declare denominators and missing data. Unknown is not zero.
  Do not rank individuals or capture raw prompts.

Record: `.agile-v/CYCLE_REVIEW.yaml` (`schemas/CYCLE_REVIEW.schema.json`); contract:
`docs/agile-v-runtime/22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md`. Validate with
`python tools/check_workflow_records.py --kind cycle-review --file .agile-v/CYCLE_REVIEW.yaml --json`.
If the Agile V checker is not available in this workspace, record the check as `NOT_AVAILABLE` (never a pass) and perform the listed checks manually.

## Formal Assurance Change Triggers

When a claim relies on optional formal proof evidence
(`docs/agile-v-runtime/23_FORMAL_ASSURANCE.md`), treat a change to the frozen
statement or specification digest, accepted assumptions or axiom inventory,
permitted toolchain/configuration, imported definitions, build flags, proof
subject or requirement baseline as an impact-assessment trigger. A proof model
or generator change alone does not automatically invalidate an independently
checked mathematical term unless it changes a material dependency or governing
policy. Record the affected obligation references and revalidation scope in
`.agile-v/REVALIDATION_LOG.md`; never edit an accepted obligation or proof
payload in place to keep a green verdict.

## Cycle Triggers

(1) New feature request. (2) Verification failure requiring REQ change. (3) Approved CR invalidating artifacts. (4) Scheduled iteration. All require Human decision.

## Re-Entry Points

| Trigger | Re-Entry | Scope |
|---|---|---|
| New feature | Stage 1 | Full pipeline new REQs; regression unchanged |
| REQ change from verification | Stage 1 | CR -> Gate 1 -> full affected; regression others |
| Bug fix (no REQ change) | Stage 3 | Build fixes; re-verify affected only |
| Scheduled | Stage 1 | Review all; full for changes; regression stable |

## Archival

On Gate 2 acceptance: snapshot living docs -> `.agile-v/cycles/CN/` (frozen). Never modify archives. DECISION_LOG and CHANGE_LOG never archived -- append-only timeline.

## Impact Analysis (per agent)

(1) Req Architect: tag REQs new/modified/deprecated/unchanged. (2) Logic Gatekeeper: re-validate new+modified only. (3) Build Agent: rebuild modified only; carry forward unchanged. (4) Test Designer: delta tests for new/modified; regression baseline for unchanged. (5) Red Team: execute delta + regression separately. (6) Compliance Auditor: cycle-tag ATM; flag unupdated links.
