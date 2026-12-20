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

Route stages are lowercase: `classify`, `specify`, `plan`, `build`, `prove`,
`release`, `operate`, `evolve`. `classify` is the entry step performed by
`agile-v-core` (risk classification) before `specify`; a route profile
(`profiles/workflows/*.yaml`) therefore lists exactly the seven stages from
`specify` to `evolve`, and a status projection may additionally report
`classify` and `closed`. The SCOPE-V phases (Specify, Constrain, Orchestrate,
Prove, Evolve, Verify) are a different, capitalised vocabulary; route `prove`
covers SCOPE-V Prove and Verify.

| Stage | Purpose | Default skills | Entry evidence | Stop condition |
|---|---|---|---|---|
| `classify` | Establish risk, scope and applicable controls (entry step, not a profile stage) | `agile-v-core` | Risk assessment, profile decision | Unknown risk, unknown authority or a risk trigger that changes the route |
| `specify` | Turn intent into a scoped, reviewed, baselined requirement set | `requirement-architect` (absorbs `references/discovery.md`, `references/ux-spec.md`), `logic-gatekeeper`; `observability-planner` with `release-manager` draft the operational acceptance | `REQUIREMENTS` v2 with scope/non-goals, findings, the operational acceptance draft included in the revision presented at Gate 1, Gate 1 approval, frozen baseline | Unresolved blocking finding, missing non-goals, missing approval |
| `plan` | Turn the baseline into a bounded execution plan | `agile-v-pipeline` (absorbs `references/control-matrix.md`), `agile-v-control-matrix` compatibility entry; `test-designer` authors the Definition of Done policy with `agile-v-pipeline` | `EXECUTION_PLAN` with dependency order, write scope, expected evidence and budgets; control matrix; DoD policy fixed before build; confirmation that the operational acceptance still matches the frozen baseline | Cycle, orphan task, overlapping parallel write, missing lineage |
| `build` | Implement only the approved baseline; design tests in parallel | `build-agent` (absorbs `references/behavioral-guardrails.md`), one domain build skill, `agile-v-behavioral` compatibility entry; `test-designer` (test design starts here, in parallel with implementation) | Artifact lineage `ART -> implements -> REQ@revision`, DoD result recorded by the Build Agent | Out-of-scope change, missing test-first evidence where required |
| `prove` | Execute the tests and challenge the result independently | `test-designer` (test execution), `red-team-verifier` (absorbs `references/quality-gates.md`), `agile-v-quality-gates` compatibility entry | `DEFINITION_OF_DONE_RESULT`, `VER` records, evidence bundle | Zero-test pass, false green, stale subject, threshold not applied, contradiction |
| `release` | Authorize and execute a scoped release | `release-manager` in parallel with `observability-planner` (monitoring live before rollout) | Gate 2 decision, exact payload, rollback rehearsal, operational acceptance | Missing approval, payload drift, missing rollback, unmonitored service |
| `operate` | Observe the released requirement and handle incidents | `observability-planner` | Expected signals, observed readings, incidents, corrective actions | Pending observation is not passing; out-of-threshold signal opens an incident |
| `evolve` | Turn outcomes into a future-baseline improvement | `agile-v-lifecycle`, `agile-v-product-owner` when used | `CYCLE_REVIEW`, CAPA/governance conversion when controls change | Attempt to change the current baseline's controls or acceptance rules |

Directive 10 requires a control matrix for non-trivial work, so the control
matrix rules (`agile-v-control-matrix` and its absorbed
`skills/agile-v-pipeline/references/control-matrix.md` module) apply at `plan`.
When no matrix applies (`L0` or trivial work), the repair-loop defaults apply
and the projection reports the control as `manual`. The standard
`agile-v-production-delivery` package installs ten discoverable entries and
their on-demand `references/`; conditional roles (`compliance-auditor`,
`threat-modeler`, `validation-agent`, the existing-repository agents) and the
profile's `high_assurance` group (`agile-v-compliance`, `safety-engineer`)
remain installable from `agile-v-regulated` or the
`agile-v-production-delivery-legacy` compatibility pack. Formal proof is an
optional claim-specific policy ([23_FORMAL_ASSURANCE.md](23_FORMAL_ASSURANCE.md));
it adds no required production skill.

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

Illustrative output of a runtime that has passed conformance; no runtime is
verified today (see [Runtime Conformance Status](../../conformance/RUNTIME_STATUS.md)).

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

Rules (each is checked by `workflow_status_findings`):

- `authority_granted` is present and `false`. A missing flag is not false.
  Authority lives in approval/authority records, never in a status projection.
- `stage` is one of the route stages plus `classify` and `closed`; `status`
  is one of the statuses below and must be allowed for the stage (§4.1).
- Every reason code is from the WORKFLOW_STATUS reason vocabulary.
- `blocked`, `evidence_stale`, `findings_unresolved`, `gate_1_pending` and
  `gate_2_pending` require at least one reason code.
- The ready statuses `baseline_frozen`, `ready_to_build`, `release_ready`,
  `operating` and `closed` cannot carry a blocking reason, the reason
  `UNKNOWN` or a non-empty `unknowns` list. Unknown usage, missing evidence or
  an unresolved provider is not zero and not "passing".
- `UNKNOWN` requires an `unknowns` list.
- Pending is not passing: `OBSERVATION_PENDING` (an open observation window or
  a signal without an observed reading) is reported only with `in_progress`
  (still observing) or `blocked`, never as `operating`, `evolve_due` or
  another status.
- `next_steps` has at most three entries; an open status (anything but
  `closed`) has at least one next step and a `next_action`. A status that
  cannot name a next action is itself a blocker.
- A `manual` or `unknown` projection cannot claim `local_guard`,
  `runtime_checked`, `isolated_execution` or `protected_effect`
  enforcement; only `advisory` or `prompt_only` (error, not a warning).
- Stage completion is not permission to advance. A frozen baseline does not
  authorize release; a green test does not authorize a merge.

Statuses: `not_initialized`, `needs_classification`, `draft_needed`,
`findings_unresolved`, `gate_1_pending`, `baseline_frozen`, `plan_pending`,
`ready_to_build`, `in_progress`, `blocked`, `verification_pending`,
`evidence_stale`, `gate_2_pending`, `release_ready`, `operating`, `evolve_due`,
`closed`.

### 4.1 Allowed status per stage

`in_progress`, `blocked` and `needs_classification` (a mid-flight risk
escalation) are allowed in every stage except `closed`.

| Stage | Allowed statuses |
|---|---|
| `classify` | `not_initialized`, `needs_classification`, `in_progress`, `blocked` |
| `specify` | `draft_needed`, `findings_unresolved`, `gate_1_pending`, `baseline_frozen`, `in_progress`, `blocked`, `needs_classification` |
| `plan` | `baseline_frozen`, `plan_pending`, `findings_unresolved`, `ready_to_build`, `in_progress`, `blocked`, `needs_classification` |
| `build` | `ready_to_build`, `evidence_stale`, `in_progress`, `blocked`, `needs_classification` |
| `prove` | `verification_pending`, `findings_unresolved`, `evidence_stale`, `gate_2_pending`, `release_ready`, `in_progress`, `blocked`, `needs_classification` |
| `release` | `gate_2_pending`, `evidence_stale`, `release_ready`, `in_progress`, `blocked`, `needs_classification` |
| `operate` | `operating`, `evidence_stale`, `evolve_due`, `in_progress`, `blocked`, `needs_classification` |
| `evolve` | `evolve_due`, `closed`, `in_progress`, `blocked`, `needs_classification` |
| `closed` | `closed` |

A violation is `STATUS_STAGE_MISMATCH`.

### 4.2 From record findings to status reason codes

Checkers report detailed finding codes (for example `SCOPE_NON_GOALS_MISSING`
or `STALE_RESULT`); a status projection uses the coarser WORKFLOW_STATUS reason
vocabulary (`MISSING_NON_GOALS`, `EVIDENCE_STALE`). The mapping is
`contracts/workflow.py::FINDING_REASON_CODES` with the per-record default
`STATUS_REASON_DEFAULTS`, applied by `status_reason_codes(kind, findings)`.
Every error finding maps: a code without an explicit row maps to its record
kind's default. A warning maps only where it has a row (a pending signal
reading is not passing).

| Record kind | Finding code | Status reason code |
|---|---|---|
| `requirements` | `SCOPE_MISSING` | `MISSING_SCOPE` |
| `requirements` | `SCOPE_OBJECTIVE_MISSING` | `MISSING_SCOPE` |
| `requirements` | `SCOPE_IN_SCOPE_MISSING` | `MISSING_SCOPE` |
| `requirements` | `SCOPE_NON_GOALS_MISSING` | `MISSING_NON_GOALS` |
| `requirements` | `BASELINE_REFERENCE_MISSING` | `BASELINE_MISSING` |
| `requirements` | any other error | `FINDINGS_UNRESOLVED` |
| `plan` | `TASK_CYCLE` | `TASK_CYCLE` |
| `plan` | `SELF_DEPENDENCY` | `TASK_CYCLE` |
| `plan` | `WRITE_SCOPE_OVERLAP` | `WRITE_SCOPE_OVERLAP` |
| `plan` | `RESOURCE_CONFLICT` | `WRITE_SCOPE_OVERLAP` |
| `plan` | `DEPENDENCY_MISSING` | `DEPENDENCY_MISSING` |
| `plan` | `REQUIREMENT_LINEAGE_MISSING` | `TRACE_GAP` |
| `plan` | any other error | `PLAN_PENDING` |
| `dod` | `TEST_ZERO` | `TEST_ZERO` |
| `dod` | `THRESHOLD_NOT_APPLIED` | `THRESHOLD_NOT_APPLIED` |
| `dod` | `SUBJECT_CHANGED` | `SUBJECT_CHANGED` |
| `dod` | `STALE_RESULT` | `EVIDENCE_STALE` |
| `dod` | `FALSE_GREEN` | `EVIDENCE_CONTRADICTORY` |
| `dod` | `CHECK_FAILED` | `FINDINGS_UNRESOLVED` |
| `dod` | `THRESHOLD_FAILED` | `FINDINGS_UNRESOLVED` |
| `dod` | any other error | `EVIDENCE_MISSING` |
| `trace` | `BASELINE_MISSING` | `BASELINE_MISSING` |
| `trace` | `REQUIREMENT_STILL_DRAFT` | `GATE_1_PENDING` |
| `trace` | `ORPHAN_ARTIFACT` | `ORPHAN_ARTIFACT` |
| `trace` | `ORPHAN_TEST` | `ORPHAN_ARTIFACT` |
| `trace` | `EVIDENCE_MISSING` | `EVIDENCE_MISSING` |
| `trace` | `ARTIFACT_EVIDENCE_MISSING` | `EVIDENCE_MISSING` |
| `trace` | `RELEASE_NODE_MISSING` | `RELEASE_PAYLOAD_INCOMPLETE` |
| `trace` | `RELEASE_PAYLOAD_INCOMPLETE` | `RELEASE_PAYLOAD_INCOMPLETE` |
| `trace` | `RELEASE_SIGNAL_MISSING` | `SIGNAL_MISSING` |
| `trace` | `OBSERVATION_MISSING` | `SIGNAL_MISSING` |
| `trace` | `SIGNAL_READING_PENDING` (warning) | `OBSERVATION_PENDING` |
| `trace` | `INCIDENT_UNTRACED` | `INCIDENT_UNTRACED` |
| `trace` | any other error | `TRACE_GAP` |
| `operational` | `OPERATIONAL_PCB_AUTHORIZATION` | `AUTHORITY_UNVERIFIED` |
| `operational` | `OPERATIONAL_PCB_AUTH_REF` | `AUTHORITY_UNVERIFIED` |
| `operational` | any other error | `FINDINGS_UNRESOLVED` |
| `cycle_review` | `CYCLE_CONTROL_CHANGE_APPROVAL` | `AUTHORITY_UNVERIFIED` |
| `cycle_review` | `CYCLE_OBSERVATION_PENDING` (warning) | `OBSERVATION_PENDING` |
| `cycle_review` | any other error | `CYCLE_REVIEW_DUE` |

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

## 7. Route closure and routing metadata

Reference semantics: `contracts/workflow.py::workflow_profile_findings`;
checker: `python tools/check_workflow_profiles.py`.

- `always_load` includes `agile-v-core`; `stages` is exactly the seven route
  stages `specify` to `evolve`, each with at least one skill.
- Every referenced skill (always-loaded, stage, conditional, preview and
  domain build skills) exists in `catalog/skills.json`, and every routing
  prerequisite of a referenced skill is itself referenced.
- A draft skill, including a draft domain build skill, needs an explicit
  `preview_skills` entry with `approval_required: true`.
- The stable packaging profile installs the always-loaded, stage and approved
  preview skills. Conditional skills may come from another package and domain
  build skills are added for the repository's language, so neither is part of
  package closure.

The deterministic router (`contracts/workflow.py::route_prompt`) used by the
routing corpus scores +2 per trigger match, -3 per negative trigger match and
+1 for the skill name. Phrases match on word boundaries with up to two extra
words inside a phrase; a negated mention ("do not design the tests") counts
neither as a request nor as a penalty. A skill is a candidate only when a
trigger or its name matched, and the route is the best candidate with a score
above zero; a prompt that only matches negative triggers routes nowhere. See
[`ROUTING_EVALUATION.md`](../ROUTING_EVALUATION.md); this is a metadata
regression check, not a live routing evaluation.

## 8. Acceptance and limits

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
