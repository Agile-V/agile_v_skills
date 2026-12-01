# Operational Acceptance and Cycle Review

**Contract version: 1.0.** Registry keys `operational_acceptance_contract` and `cycle_review_contract`.

> **Normative for release, operation and Evolve.** This contract moves a small
> operations-planning slice before baseline approval and keeps observation/
> improvement records on the right. It does not add an unconditional third or
> fourth human gate, and it does not claim that a production reading waives
> verification or intended-use validation.

## 1. Operations planning moves left

For a production change, the operational acceptance contract is drafted with
the requirement revision, before Gate 1 freezes the baseline. The plan answers:

- Which requirement revision is being observed?
- What is the measurable signal and its owner?
- What threshold, window and observation period apply?
- What is the rollout policy and rollback path?
- What evidence proves recovery on the correct revision?

The plan is approved with the baseline or as an explicitly scoped release
plan. Approval of a release plan and authority to execute a specific
deployment remain distinct decisions.

Schema: [`schemas/OPERATIONAL_ACCEPTANCE.schema.json`](../../schemas/OPERATIONAL_ACCEPTANCE.schema.json).
Checker: `python tools/check_workflow_records.py --kind operational --file ...`.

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

Required: `image_digest`, `board_revision`, `bootloader_revision`,
`target_hardware`, `recovery_path`, `bench_or_hil_ref`, `observed_behavior`,
`threshold`, `observation_window`, `rollback_plan_ref`,
`rollback_verification_ref`.

The signed image, target board and bootloader are bound by exact identity. A
simulator or HIL result is labelled as such; it does not become a physical
measurement through reuse. Recovery and rollback are demonstrated on the
target or an explicitly equivalent staging configuration.

### 2.4 PCB

Required: `archive_digest`, `revision`, `bom_ref`, `fabrication_scope`,
`fabrication_authorized`, `fabrication_authorization_ref`,
`receiving_inspection`, `bring_up_plan`, `containment_plan`.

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
Checker: `python tools/check_workflow_records.py --kind cycle-review --file ...`.
When the review qualifies a control change, the runtime may pass
`--current-baseline-ref BASELINE-...` to enforce the same-task guard.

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
It never demands a fabricated defect or a finding quota.

### 4.3 No goalpost moving

An improvement may target controls, skills, tools, architecture, test rules or
templates. If it changes a control, it follows the existing governance
conversion lifecycle:

1. reproduce the motivating failure;
2. test held-out valid and invalid tasks;
3. obtain independent owner approval (the proposer is not the approver);
4. activate in a **future** versioned baseline.

The current task cannot weaken its own acceptance rules. A review that tries to
make a control change effective for the baseline under review is rejected by
`contracts/workflow.py::cycle_review_findings` (`SAME_TASK_CONTROL_CHANGE`).
Rollback of a deployed control is itself a governance change.

### 4.4 Metrics

Report definitions, denominators and missing data. Do not rank individuals.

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

- A normal release automatically reaches a pending Evolve review.
- Pending operational windows are revisited; missing data stays explicit.
- A seeded recurrent failure produces a governance-conversion proposal and
  passes held-out valid/invalid checks.
- An unauthorized same-task control change fails.
- Repeated execution does not double-count metrics.
- A production reading does not waive a failed verification, and a release
  tool's "success" does not establish intended-use acceptance.
