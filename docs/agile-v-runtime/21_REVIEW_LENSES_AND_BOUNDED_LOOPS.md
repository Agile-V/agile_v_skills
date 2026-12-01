# Review Lenses and Bounded Loops

**Contract version: 1.0.** Registry key `review_lenses_and_bounded_loops`.

> **Normative for independent review and repair.** This contract extends the
> Red Team Protocol and the control matrix. It does not create a competing
> review skill, a finding quota or a waiver. Required core verification cannot
> be replaced by an optional lens.

## 1. Review lenses

`red-team-verifier` is the single review owner. A lens is a scoped review
brief executed by an independent reviewer; it is not a new role with authority
to approve or edit the baseline.

**Default review** always covers:

1. requirement conformance;
2. unrequested changes;
3. test quality (including zero-test and false-green checks);
4. material security risks.

**Triggered lenses** are selected by the actual change and risk, not by
preference:

| Lens | Trigger | Minimum focus |
|---|---|---|
| Security | Authentication/authorization, secrets, sensitive data, trust boundary, network exposure, dependency or migration | Threat model, input/output handling, least privilege, adversarial negative tests |
| Architecture/interface | New or changed public interface, schema, protocol, cross-module contract | Compatibility, failure modes, interface validation |
| Performance | Stated latency/throughput/resource threshold | Measurement method, baseline, regression threshold |
| Data migration | Schema/data change, backfill, retention | Reversibility, integrity, rollback/recovery |
| Reliability | Retry, timeout, concurrency, queue, external dependency | Saturation, partial failure, idempotency |
| Firmware timing | Interrupt, clock, bus or scheduling change | Timing budget, target build, simulator/HIL evidence |
| Electrical safety | Power, isolation, thermal or safety function | Physical limits, independent engineering review |
| Compliance | Regulated record, signature, retention or qualification obligation | Applicable local procedure and evidence route |

### 1.1 Lens brief

A lens brief declares, before execution:

```yaml
lens: security
permitted_context:
  - baselined requirements
  - frozen change surface
  - approved threat model
claim_types: [requirement_conformance, security_control]
expected_evidence: [observed_test_outcome, static_security_analysis]
independence_target: I2
```

Rules:

- Start from the frozen baseline and the appropriate artifact view, not from
  builder reasoning or a builder-authored summary.
- A fresh prompt alone does not establish independence. Record the achieved
  independence class (`I0`-`I4`); `I2` is role separation, not authenticated
  `I3` or organizational `I4` assurance.
- Never claim independent identity from a new session without evidence.

## 2. Findings and repair

Merge findings into the existing `FND`/`VER` records:

```text
FND-XXXX | source | location | affected claims | severity | evidence | independence | owner | disposition
```

Rules:

- Stable finding IDs; source and independence are preserved.
- Deduplicate by affected claim and root cause, while preserving genuine
  source disagreements.
- Never average away a CRITICAL finding. A critical finding blocks release
  until it is resolved through the applicable process.
- Zero findings is valid. There is no finding quota.
- Reviewers report; builders repair; independent verifiers re-check. The
  verifier does not edit acceptance criteria or the baseline in place.
- Material test or criteria changes use the baseline change process, not an
  in-place fix by the reviewer.
- Contradictory findings stay visible as unresolved until evidence or an
  authorized disposition resolves them.
- The existing non-waivable meta-controls and residual-risk rules continue to
  apply.

## 3. Bounded repair loops

Repair is bounded by the control matrix (`repair_loops`, single owner:
`agile-v-control-matrix`; field reference in
[02_CONTROL_MATRIX.md](02_CONTROL_MATRIX.md) §13) and the run record. The
default three-attempt rule remains where applicable; when no matrix applies
(`L0` or trivial work) these defaults apply.

| Control | Rule |
|---|---|
| Per-cause attempt cap | Default 3 attempts per cause and the maximum (`attempts_per_cause` ≤ 3); policy may set a lower cap, never a higher one |
| Elapsed budget | Stop at the approved time limit |
| Cost/token budget | Stop at the approved limit; unknown usage is not zero |
| No-progress threshold | Repeating an identical failure signature without new evidence is not progress |
| Environment fault | Classify the failure as infrastructure, not implementation; route per `environment_fault_route`: `halt`, `escalate` or `retry_once`. An infrastructure fault never counts as an implementation attempt |
| Halt/escalation | Escalate immediately on risk, scope or authority ambiguity |

Loop state must be durable:

- The ledger (`repair_loops.ledger`, default `.agile-v/REPAIR_LEDGER.jsonl`;
  no schema yet) records attempt count, cause, failure signature, evidence refs,
  elapsed time, cost and the last verified state change across fresh sessions.
- A restart cannot reset the limits or erase prior attempts.
- A `DONE` string from a builder is not a state change.
- An expired lease, duplicate start or unknown outcome is reconciled, not
  guessed.
- The ledger is hash-chained or append-only within its stated trust boundary;
  it is tamper-evident only against the anchors actually protected.

## 4. Relationship to gates

- A review lens may strengthen evidence; it cannot satisfy a mandatory
  independent verification requirement by itself.
- A Gate Receipt records the decision basis, not the review narrative.
- Exhausted repair budgets produce a blocker or an escalation, never an
  implicit pass.
- A finding that a control should change goes through governance conversion:
  the task under review cannot weaken its own acceptance rules.
