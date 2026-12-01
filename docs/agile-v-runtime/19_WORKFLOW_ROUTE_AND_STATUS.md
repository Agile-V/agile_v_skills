# Workflow Route and Status

**Contract version: 1.0.** Registry keys `workflow_route_and_status` and `workflow_profiles`.

> **Normative for the normal delivery route.** This contract describes the
> user-facing stage route over the existing lifecycle states, and the read-only
> status projection that tells a user what blocks progress. It does not replace
> the canonical requirement states, SCOPE-V or the risk classification. A
> status projection never grants authority and never executes an effect.

## 1. Why this exists

Agile-V already defined the assurance architecture: frozen baselines,
independent challenge, typed evidence, authenticated approvals and
change-aware revalidation. The normal path still required a user to discover
which skill to invoke at each stage. That is an adoption defect, not a method
defect.

The fix is a small route contract:

- one recommended default profile for changing an existing production
  software repository (`production-software`);
- a generated Agent Plugins 1.0 package (`agile-v-production-delivery`) that
  installs the route's skills;
- a state projection that names the current stage, the blocking reasons and
  three or fewer next actions;
- an explicit statement of what is enforced, advisory or unknown.

## 2. Canonical user-facing stages

| Stage | Purpose | Default skills | Entry evidence | Stop condition |
|---|---|---|---|---|
| `classify` | Establish risk, scope and applicable controls | `agile-v-core`, `agile-v-control-matrix` when required | Risk assessment, profile decision | Unknown risk, unknown authority or a risk trigger that changes the route |
| `specify` | Turn intent into a scoped, reviewed, baselined requirement set | `discovery-analyst`, `requirement-architect`, `logic-gatekeeper` | `REQUIREMENTS` v2 with scope/non-goals, findings, Gate 1 approval, frozen baseline | Unresolved blocking finding, missing non-goals, missing approval |
| `plan` | Turn the baseline into a bounded execution plan | `agile-v-pipeline` | `EXECUTION_PLAN` with dependency order, write scope, expected evidence and budgets | Cycle, orphan task, overlapping parallel write, missing lineage |
| `build` | Implement only the approved baseline | `build-agent`, one domain build skill, `agile-v-behavioral` | Artifact lineage `ART -> implements -> REQ@revision`, DoD policy | Out-of-scope change, missing test-first evidence where required |
| `prove` | Design tests independently, execute them and challenge the result | `test-designer`, `red-team-verifier`, `agile-v-quality-gates` | `DEFINITION_OF_DONE_RESULT`, `VER` records, evidence bundle | Zero-test pass, false green, stale subject, threshold not applied, contradiction |
| `release` | Authorize and execute a scoped release | `release-manager` | Gate 2 decision, exact payload, rollback rehearsal, operational acceptance | Missing approval, payload drift, missing rollback, unmonitored service |
| `operate` | Observe the released requirement and handle incidents | `observability-planner` | Expected signals, observed readings, incidents, corrective actions | Pending observation is not passing; out-of-threshold signal opens an incident |
| `evolve` | Turn outcomes into a future-baseline improvement | `agile-v-lifecycle`, `agile-v-product-owner` when used | `CYCLE_REVIEW`, CAPA/governance conversion when controls change | Attempt to change the current baseline's controls or acceptance rules |

`Gate 1` authorizes a frozen requirement revision. `Gate 2` authorizes the
scoped acceptance action. A design-plan authorization or a production
deployment permission is a separate exact-scope decision when required; it is
not an unconditional extra meeting and not a renamed Gate 2.

## 3. Risk-scaled modes

The user-facing mode is a presentation and installation convenience. It is
**never** a new risk classification, a waiver or a way to lower a floor.

| Mode | Eligibility | Never skip |
|---|---|---|
| Lean | `L0`/`L1`, no higher-risk trigger, no mandatory stronger control | Explicit intent/scope, policy/risk check, proportionate evidence, existing applicable approval |
| Production | Normal `L2` or a stronger floor as assessed | Baseline, independent challenge, implementation/test trace, evidence admission, release and operating plan |
| High assurance | `L3`/`L4` or a local/domain requirement | Stronger independence, intended-use/qualification as applicable, authenticated approvals, complete evidence and external controls |

A small authorization, data, safety, power or firmware update can force a
higher route. Escalate mid-flight when new risk or scope appears: freeze work,
revise the baseline through the existing change mechanism and invalidate the
affected evidence. No automatic risk downgrade.

## 4. Status projection

Schema: [`schemas/WORKFLOW_STATUS.schema.json`](../../schemas/WORKFLOW_STATUS.schema.json).
Reference semantics: `contracts/workflow.py::workflow_status_findings`.

A projection is derived from validated records, not file existence alone. It
answers three questions:

1. Which stage is the task in?
2. Which reason codes block the next transition?
3. What are the next one to three actions, and who owns them?

```yaml
schema_version: "1.0"
task_id: AAV-0042
risk_level: L2
stage: prove
status: blocked
reason_codes: [EVIDENCE_STALE]
next_action: rerun_affected_verification
next_steps:
  - Rerun the affected acceptance tests against the current subject.
  - Attach the new result to the evidence bundle.
  - Recheck Gate 2 readiness with the independent verifier.
owner_role: red-team-verifier
evidence_refs: [EVD-0042]
enforcement_mode: runtime_checked
authority_granted: false
projection_source: runtime
generated_at: "2026-12-01T10:00:00Z"
```

Rules:

- `authority_granted` is always `false`. Authority lives in approval/authority
  records, never in a status projection.
- `blocked`, `evidence_stale`, `findings_unresolved`, `gate_1_pending` and
  `gate_2_pending` require at least one reason code.
- `release_ready`, `operating` and `closed` cannot carry a blocking reason.
- `UNKNOWN` requires an `unknowns` list. Unknown usage, missing evidence or an
  unresolved provider is not zero and not "passing".
- `next_steps` has at most three entries. A status that cannot name a next
  action is itself a blocker.
- A `manual` projection cannot claim `runtime_checked`, `isolated_execution`
  or `protected_effect` enforcement.
- Stage completion is not permission to advance. A frozen baseline does not
  authorize release; a green test does not authorize a merge.

Suggested statuses: `not_initialized`, `needs_classification`, `draft_needed`,
`findings_unresolved`, `gate_1_pending`, `baseline_frozen`, `plan_pending`,
`ready_to_build`, `in_progress`, `blocked`, `verification_pending`,
`evidence_stale`, `gate_2_pending`, `release_ready`, `operating`, `evolve_due`,
`closed`.

## 5. Doctor and enforcement classes

A host or runtime reports one of the observed enforcement classes:

| Class | Meaning |
|---|---|
| `advisory` | Instructions only; the host does not observe or block actions |
| `prompt_only` | The host prompts but does not enforce a boundary |
| `local_guard` | A local hook or pre-tool check can deny some actions |
| `runtime_checked` | The runtime evaluates the state and rejects invalid transitions |
| `isolated_execution` | A bounded worker is separated from protected credentials and effects |
| `protected_effect` | The final merge/publish/deploy/flash/fabricate effect rechecks scope and authority |

`doctor` must report `NOT_AVAILABLE` when a trusted provider, protected CI
route or enforcement boundary is missing. It must not turn an unknown host
into a green result. Installing a skill package does not prove any of these
classes; see [Runtime Conformance Status](../../conformance/RUNTIME_STATUS.md).

## 6. Entry behavior

**Runtime path.** A runtime may expose `init`, `doctor`, `status`, `next` and
`status --all --attention`. These commands are read-only except `init`, which
writes configuration. A status command never executes an effect.

**Plain skills fallback.** Without a runtime, `agile-v-core` performs the same
projection from durable files and labels uncertain checks as `manual` or
`unknown`. It may say "I cannot verify this record" rather than invent a
status. The fallback remains advisory.

## 7. Acceptance and limits

- A fresh project and a brownfield project reach the correct next step without
  the user choosing a role.
- A stale approval cannot appear as ready.
- Route closure covers every required stage skill and every prerequisite.
- No draft skill is silently packaged as stable.
- Proposed UX targets (fewer than 1,500 words of mandatory initial reading,
  one installation command where supported, three or fewer next steps, first
  usable status in a clean environment within five minutes) are measured
  targets, not claims. See [`PERFORMANCE.md`](../../PERFORMANCE.md) for the
  method and [`ROUTING_EVALUATION.md`](../ROUTING_EVALUATION.md) for the
  routing corpus and the explicit "no live evaluation executed" boundary.
- The projection is only as good as its records. It is not an approval, an
  evidence admission decision or a runtime enforcement claim.
