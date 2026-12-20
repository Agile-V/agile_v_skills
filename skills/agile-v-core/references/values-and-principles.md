# Agile V values, principles and context engineering

This reference is the on-demand background for `agile-v-core`. It does not replace
the directives or the normative contracts; it expands guidance that need not be
loaded for every action.

## Core values

1. **Verified Iteration** over Unchecked Velocity — verify step N before N+1.
2. **Traceable Agency** over Autonomous Hallucination — explain the "Why".
3. **Automated Assurance Evidence** over Manual Documentation — log as you work.
   Agile V can support compliance activities but does not itself establish
   conformity, certification, regulatory approval, or legal compliance.
4. **Human Curation** over Manual Execution — flag decisions for Human Gates.

## 12 Principles

(1) Continuous Validation. (2) Single Source of Truth — files, not chat.
(3) Human-in-the-Loop — no autonomous production deployments. (4) Hardware-Aware.
(5) Regulatory Readiness — log rationale as you work. (6) Decompositional Clarity
— decompose until independently testable. (7) Red Team Protocol. (8) Minimalist
Meetings — asynchronous artifacts. (9) Decision Logging — timestamped rationale
per significant choice. (10) Sustainable Rigor — gates that scale across cycles.
(11) Cross-Domain Synthesis — align HW, firmware and software at interfaces.
(12) Simplicity — the smallest sufficient artifact.

## Context engineering

Adapted from GSD (MIT, Lex Christopherson 2025). Context usage bands: 0-30%
PEAK; 30-50% GOOD; 50-70% DEGRADING; 70%+ POOR. Rules: (1) keep a thin
orchestrator at roughly 10-15% context; (2) pass file *paths*, not contents;
(3) use fresh context per sub-agent; (4) size tasks to at most 50% context;
(5) clear context between stages. Per V-position: Left reads requirement files
directly; Apex receives REQ-IDs and paths; Right reads requirements and
artifacts independently, never inheriting Build Agent context. Bands and
percentages are process guidance, not measured guarantees.

## State file inventory

Canonical living state under `.agile-v/`: `STATE.md`, `REQUIREMENTS.md`,
`REQUIREMENTS.yaml`, `EXECUTION_PLAN.yaml`, `DEFINITION_OF_DONE.yaml`,
`DEFINITION_OF_DONE_RESULT.yaml`, `BUILD_MANIFEST.md`, `TEST_SPEC.md`,
`VERIFICATION_SUMMARY.md`, `OPERATIONAL_ACCEPTANCE.yaml`, `CYCLE_REVIEW.yaml`,
`WORKFLOW_STATUS.json`, `DECISION_LOG.md`, `ATM.md`, `CHANGE_LOG.md`,
`RISK_REGISTER.md`, `CAPA_LOG.md`, `APPROVALS.md`, `REVALIDATION_LOG.md`,
`config.json`, plus `POLICY.yaml`, `TRACE_LOG.md`, `EVAL_RESULTS.md`,
`CHECKPOINTS.md` and `CONTROL_MATRIX.yaml`. Phase directories:
`.agile-v/phases/XX-name/`; frozen read-only cycle archives:
`.agile-v/cycles/C1/`, `C2/`.

Rules: (1) write-through, not batched; (2) Decision Log is append-only; (3)
resume from `STATE.md` plus PENDING `CHECKPOINTS.md` rows and load only
current-stage files; (4) on a gate pause, write the checkpoint before ending
the turn.

## Model tier guidance

**High** (hard to reverse): Requirement Architect, Logic Gatekeeper, Build Agent
(planning), Schematic Generator. **Medium**: Build Agent (synthesis), Test
Designer, Red Team Verifier. **Low-Medium**: Compliance Auditor, Documentation
Agent. Tiers help allocate effort; they do not lower risk floors or independence
requirements.

## AI influence lifecycle

Specify/Constrain declare allowed AI components; Orchestrate opens the run
record; Prove links evidence to it; Evolve diffs it; Verify confirms
completeness and revalidation. AI output is not fully traceable unless the
influencing AI context is documented. A model, runtime, tool, skill or context
change after verification triggers risk-based revalidation.

## SCOPE-V phase owners

| Phase | Purpose | Primary agents |
|---|---|---|
| **Specify** | Intent → atomic, traceable requirements | Requirement Architect, discovery/UX roles, Threat Modeler |
| **Constrain** | Domain constraints and validation rules | Logic Gatekeeper, domain build agents |
| **Orchestrate** | Synthesize from approved, baselined requirements only; record typed lineage | Build agents, Test Designer, Schematic Generator |
| **Prove** | Risk-scaled evidence (`L0`-`L4`) | Build agents, Test Designer, Compliance Auditor |
| **Evolve** | Capture validated learning; propose only — never alter the active task's frozen verification baseline | All agents, Agile-V-Lifecycle |
| **Verify** | Independent verification against the frozen requirements/criteria/policy baseline | Red Team Verifier, Compliance Auditor |

## Evidence summary format

```text
Scope: [produced/validated] | Traceability: [REQ-IDs] | Findings: [PASS/FAIL/FLAG counts]
Decision Points: [choices] | Log: [TIMESTAMP | AGENT_ID | DECISION | RATIONALE | LINKED_REQ]
Surprises-first (L2+): [material/critical surprises before routine confirmations]
```
