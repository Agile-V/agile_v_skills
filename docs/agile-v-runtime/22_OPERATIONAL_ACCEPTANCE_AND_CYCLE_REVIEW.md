# Operational Acceptance and Cycle Review

**Contract version: 1.0.** Registry keys `operational_acceptance_contract` and `cycle_review_contract`.

> **Normative for release, operation and Evolve.** This contract moves a small
> operations-planning slice before baseline approval and keeps observation/
> improvement records on the right. It does not add an unconditional third or
> fourth human gate, and it does not claim that a production reading waives
> verification or intended-use validation.

## 1. Operations planning moves left

For a production change, the operational acceptance contract is drafted with
the requirement revision, before Gate 1 freezes the baseline.
`observability-planner` drafts it with `release-manager`;
`requirement-architect` includes it in the revision presented at Gate 1.
During `plan`, `agile-v-pipeline` only confirms that it still matches the
frozen baseline. `release-manager` owns the record contract. After Gate 2,
`release-manager` and `observability-planner` work in parallel (monitoring is
live before rollout), followed by operate, the cycle review and
`agile-v-lifecycle`. The plan answers:

- Which requirement revision is being observed?
- What is the measurable signal and its owner?
- What threshold, window and observation period apply?
- What is the rollout policy and rollback path?
- What evidence proves recovery on the correct revision?

The plan is approved with the baseline or as an explicitly scoped release
plan. Approval of a release plan and authority to execute a specific
deployment remain distinct decisions.

Schema: [`schemas/OPERATIONAL_ACCEPTANCE.schema.json`](../../schemas/OPERATIONAL_ACCEPTANCE.schema.json).
Reference semantics: `contracts/workflow.py::operational_acceptance_findings`.
Checker: `python tools/check_workflow_records.py --kind operational --file ...`.

The optional `stage` field records where the record is evaluated:
`specify`, `plan`, `build` or `prove` for the drafted plan, `release` or
`operate` once it is used for the release decision. A record without `stage`
is evaluated as a release record. Artifact identity and fabrication
authorization that cannot exist before the artifact does (firmware
`image_digest`; PCB `archive_digest`, `fabrication_authorized`,
`fabrication_authorization_ref`) are required from `release`; when present
earlier they are still checked.

Checks for every kind: `schema_version` is `1.0`; `requirement_ref` is
`REQ-XXXX@revision`; `owner_role` is set; `artifact_kind` is one of the four
kinds below. A `threshold` has an operator (`ge`, `gt`, `le`, `lt`, `eq`,
`neq`), a numeric value and a duration window such as `15m`; an
`observation_window` is a duration.

## 2. Domain-appropriate evidence

A software service, a library, firmware and a PCB do not share the same
operating model. Do not force a canary dashboard onto a package or pretend a
physical fabrication is reversible.

### 2.1 Software service

Required: `signal`, `measurement_ref`, `threshold`, `observation_window`,
`rollout_policy_ref`, `rollback_plan_ref`, `rollback_verification_ref`,
`owner_role`.

- The signal is bounded and measurable; the measurement reference is an
  approved query, not free text.
- The rollback path is rehearsed on the correct revision, not just written.
- An out-of-threshold signal opens an incident; a missing reading is pending,
  not passing.

### 2.2 Library or package

Required: `publication_integrity` (for example Sigstore attestation and exact
artifact digest), `install_compatibility` (the supported consumer matrix), and
`deprecation_recovery` (yank/re-publish/previous-version instructions).

A library has no runtime canary. Consumer feedback and installation results
are the operational signals. A `signal` plus `measurement_ref` on a library is
reported as a warning, not silently treated as a service SLO.

### 2.3 Firmware

Required: `signal`, `measurement_ref`, `board_revision`,
`bootloader_revision`, `target_hardware`, `recovery_path`, `bench_or_hil_ref`,
`observed_behavior`, `threshold`, `observation_window`, `rollback_plan_ref`,
`rollback_verification_ref`; from `release`, `image_digest` (full sha256).

The signed image, target board and bootloader are bound by exact identity. A
simulator or HIL result is labelled as such; it does not become a physical
measurement through reuse. Recovery and rollback are demonstrated on the
target or an explicitly equivalent staging configuration.

### 2.4 PCB

Required: `revision`, `bom_ref`, `fabrication_scope`,
`receiving_inspection`, `bring_up_plan`, `containment_plan`; from `release`,
`archive_digest` (full sha256), `fabrication_authorized: true` and
`fabrication_authorization_ref`. The record drafted before Gate 1 declares
`stage: specify` and leaves fabrication unauthorized; `fabrication_authorized:
true` at any stage requires `fabrication_authorization_ref`.

The exact reviewed manufacturing archive is identified by full digest. Physical
fabrication requires explicit human authorization and an appropriate
cancellation/containment plan; it is not treated as a reversible deployment.
Receiving inspection and bring-up measurements are the post-manufacture
evidence.

### 2.5 Synthetic readings

Any simulated, replayed or staging reading sets `synthetic: true` and a clear
`synthetic_label`. It is useful evidence of a route, not a production
observation. Test/trace success alone does not establish intended-use
validation or safety.

## 3. Release payload identity and rollback

Before a protected effect, verify:

- the exact candidate, policy, risk level and single-use authority still match
  the decision;
- the release payload digest equals the approved artifact digest;
- the environment and deployment identity are the intended ones;
- the rollback plan targets the previous approved payload and has been
  rehearsed where required;
- an idempotency/reservation record exists, and an unknown external outcome is
  reconciled rather than assumed successful.

A release plan does not authorize an effect. The effect adapter rechecks at the
boundary and records a result receipt.

## 4. Cycle review (Evolve)

Schema: [`schemas/CYCLE_REVIEW.schema.json`](../../schemas/CYCLE_REVIEW.schema.json).
Reference semantics: `contracts/workflow.py::cycle_review_findings`.
Checker: `python tools/check_workflow_records.py --kind cycle-review --file ...`.
The review names the baseline under review in `baseline_ref`; a trusted caller
may additionally pass `--current-baseline-ref BASELINE-...`. The same-task
guard compares every control change with both (§4.3).

Checks: `review_kind` is `release`, `merge`, `batch` or `incident`; a
`release` review has `release_ref`; an open observation window
(`observation_window_closed` not `true`) is reported as pending (warning), not
closed. Each improvement has a unique `IMP-` id, `owner_role`, `due_date`,
non-empty `evidence_refs` and a status (`proposed`, `approved`, `deployed`,
`validated`, `rejected`); `validated` requires `effectiveness_evidence`.

A cycle review is a compact view over existing records, not a new
corrective-action ontology. It links delivery facts, operating outcomes,
improvements, owners, due dates and effectiveness evidence.

### 4.1 Timing

| Change | Default review point |
|---|---|
| Production release | Within five business days of the release, after the observation window closes |
| Merge without release | At the next ordinary review |
| Lean batch | After ten changes or fourteen days, whichever comes first |
| Serious incident | Immediate handling; do not wait for a batch |

These are defaults, not legal requirements. A safety fix is not blocked because
an unrelated retrospective is overdue; risk and authority policy determine
escalation.

### 4.2 What to capture

- Trusted delivery facts and their source.
- Unknowns and significant failures.
- Affected requirement/risk and a root-cause hypothesis.
- Improvement candidate, accountable owner, due date and evidence refs.
- Effectiveness evidence once the improvement is validated.

The review may say `no_material_improvement: {proposed: false, rationale: ...}`.
It never demands a fabricated defect or a finding quota. A review with an
empty `improvements` list must say so this way (schema and
`CYCLE_IMPROVEMENT_OR_RATIONALE`).

### 4.3 No goalpost moving

An improvement may target controls, skills, tools, architecture, test rules or
templates. If it changes a control, it follows the existing governance
conversion lifecycle:

1. reproduce the motivating failure;
2. test held-out valid and invalid tasks;
3. obtain independent owner approval (the proposer is not the approver);
4. activate in a **future** versioned baseline.

The current task cannot weaken its own acceptance rules. An improvement with
`changes_controls: true` needs `governance_conversion_ref`,
`independent_approval_ref`, `effective_for_future_baseline: true` and an
`effective_baseline_ref` naming the future baseline
(`CYCLE_CONTROL_CHANGE_BASELINE_MISSING` without it). A review that makes a
control change effective for the baseline under review (`baseline_ref`) or
the trusted current baseline is rejected by
`contracts/workflow.py::cycle_review_findings` (`SAME_TASK_CONTROL_CHANGE`).
Rollback of a deployed control is itself a governance change.

### 4.4 Metrics

Report definitions, denominators and missing data. Do not rank individuals.
Every metric has an explicit `denominator`. `value` is a number, or `null`
with `missing_data: true` and a `missing_reason`; a metric that declares
`missing_data: true` must not also carry a value, and a `null` value without
`missing_data: true` is rejected (missing is not zero).

| Metric | Measurement |
|---|---|
| Time to first verified change | Installation start to admitted task; separate human waiting and active execution |
| Lead time | Accepted work start to protected effect, with consistent start/end |
| Change failure rate | Failed eligible released changes / released changes with a closed observation window; unknown/pending separate |
| Recovery time | Detected impact to verified restoration; not guessed from commit messages |
| Evidence freshness / coverage | Required claim properties with current admissible evidence / required properties |
| False authorization and false rejection | Against independently labelled expected outcomes |
| Revalidation precision | Correctly invalidated/reused items versus oracle; report false reuse and unnecessary rerun |
| Cost and token use | Observed provider/session totals per accepted change; unknown separate |
| Review effort | Human active minutes and waiting; not per-person productivity |
| Rework and loop outcomes | Attempts, repeated signatures, halts, escalations and reasons |

OpenTelemetry is correlation and observability, never automatic evidence
authority. Source identity and exact subject still govern admission. Do not
capture raw prompts, secrets or personal data. Compare trends only where
denominators and sample sizes support the comparison.

## 5. Acceptance and limits

- A conforming runtime moves a normal release to a pending Evolve review.
- Pending operational windows are revisited; missing data stays explicit.
- A seeded recurrent failure produces a governance-conversion proposal and
  passes held-out valid/invalid checks.
- An unauthorized same-task control change fails.
- Repeated execution does not double-count metrics.
- A production reading does not waive a failed verification, and a release
  tool's "success" does not establish intended-use acceptance.
