# Agile-V runtime contracts: navigation index

> **Contract version: 1.0.** This is the single navigation index over the existing numbered documents. The numbered documents remain the canonical contracts; this page only groups them into six reading topics and names one short quickstart and one real golden journey. A document is not repeated outside this index (the [documentation hub](../README.md) links here instead of re-listing every numbered contract).

## Six topics

### Lifecycle And Requirements

Lifecycle states, risk classification, scoped requirements and baseline identity.

| Document | Scope |
|---|---|
| [Lifecycle, requirements, schemas and evidence types](01_SCHEMAS.md) | `docs/agile-v-runtime/01_SCHEMAS.md` |
| [Canonical lifecycle states, Gate 1, baseline and typed lineage](03_CANONICAL_LIFECYCLE_CONTRACT.md) | `docs/agile-v-runtime/03_CANONICAL_LIFECYCLE_CONTRACT.md` |
| [Risk classification L0-L4 and minimum evidence](04_RISK_CLASSIFICATION.md) | `docs/agile-v-runtime/04_RISK_CLASSIFICATION.md` |
| [Golden journey overview](../GOLDEN_JOURNEY.md) | `docs/GOLDEN_JOURNEY.md` |

### Planning And Execution

Control matrix, execution plans, Definition of Done, status projection and bounded loops.

| Document | Scope |
|---|---|
| [Control matrix, bounded repair loops and agent controls](02_CONTROL_MATRIX.md) | `docs/agile-v-runtime/02_CONTROL_MATRIX.md` |
| [Workflow route and status projection](19_WORKFLOW_ROUTE_AND_STATUS.md) | `docs/agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md` |
| [Execution plans, Definition of Done and stage-aware trace](20_EXECUTION_PLAN_DOD_AND_TRACE.md) | `docs/agile-v-runtime/20_EXECUTION_PLAN_DOD_AND_TRACE.md` |
| [Review lenses and bounded repair loops](21_REVIEW_LENSES_AND_BOUNDED_LOOPS.md) | `docs/agile-v-runtime/21_REVIEW_LENSES_AND_BOUNDED_LOOPS.md` |

### Evidence And Proofs

Evidence admission, adapter registry, trusted context, formal assurance and qualification evidence.

| Document | Scope |
|---|---|
| [GxP DQ/IQ/OQ/PQ qualification contract](06_GXP_QUALIFICATION_CONTRACT.md) | `docs/agile-v-runtime/06_GXP_QUALIFICATION_CONTRACT.md` |
| [Evidence admission contract](07_EVIDENCE_ADMISSION_CONTRACT.md) | `docs/agile-v-runtime/07_EVIDENCE_ADMISSION_CONTRACT.md` |
| [Change-aware revalidation contract](10_CHANGE_AWARE_REVALIDATION.md) | `docs/agile-v-runtime/10_CHANGE_AWARE_REVALIDATION.md` |
| [Trusted admission context](14_TRUSTED_ADMISSION_CONTEXT.md) | `docs/agile-v-runtime/14_TRUSTED_ADMISSION_CONTEXT.md` |
| [Evidence adapter registry](15_EVIDENCE_ADAPTER_REGISTRY.md) | `docs/agile-v-runtime/15_EVIDENCE_ADAPTER_REGISTRY.md` |
| [Formal assurance (optional extension)](23_FORMAL_ASSURANCE.md) | `docs/agile-v-runtime/23_FORMAL_ASSURANCE.md` |

### Authority And Gates

Independence classes, exceptions and waivers, risk assessment and approvals.

| Document | Scope |
|---|---|
| [Independence classes I0-I4](08_INDEPENDENCE_CLASSES.md) | `docs/agile-v-runtime/08_INDEPENDENCE_CLASSES.md` |
| [Exception and waiver contract](09_EXCEPTION_AND_WAIVER_CONTRACT.md) | `docs/agile-v-runtime/09_EXCEPTION_AND_WAIVER_CONTRACT.md` |
| [Risk assessment v2](11_RISK_ASSESSMENT_V2.md) | `docs/agile-v-runtime/11_RISK_ASSESSMENT_V2.md` |

### Operations And Evolve

Operational acceptance, cycle review, governance conversion, context trust, telemetry and delegation.

| Document | Scope |
|---|---|
| [Agent tool, MCP and A2A delegation contract](05_AGENT_TOOL_AND_DELEGATION_CONTRACT.md) | `docs/agile-v-runtime/05_AGENT_TOOL_AND_DELEGATION_CONTRACT.md` |
| [Governance conversion contract](12_GOVERNANCE_CONVERSION.md) | `docs/agile-v-runtime/12_GOVERNANCE_CONVERSION.md` |
| [Context trust contract](16_CONTEXT_TRUST_CONTRACT.md) | `docs/agile-v-runtime/16_CONTEXT_TRUST_CONTRACT.md` |
| [OpenTelemetry contract](17_OPENTELEMETRY_CONTRACT.md) | `docs/agile-v-runtime/17_OPENTELEMETRY_CONTRACT.md` |
| [Operational acceptance and cycle review](22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md) | `docs/agile-v-runtime/22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md` |

### Extensions And Conformance

Capability composition, extensions, graduation policy, routing evaluation and conformance.

| Document | Scope |
|---|---|
| [Skill graduation policy](13_SKILL_GRADUATION_POLICY.md) | `docs/agile-v-runtime/13_SKILL_GRADUATION_POLICY.md` |
| [Capability composition and packaging](18_CAPABILITY_COMPOSITION.md) | `docs/agile-v-runtime/18_CAPABILITY_COMPOSITION.md` |
| [Issue #42 implementation evidence (historical)](ISSUE_42_EVIDENCE.md) | `docs/agile-v-runtime/ISSUE_42_EVIDENCE.md` |
| [Contributing evidence adapters](../CONTRIBUTING_EVIDENCE_ADAPTERS.md) | `docs/CONTRIBUTING_EVIDENCE_ADAPTERS.md` |
| [Installation profiles](../INSTALL_PROFILES.md) | `docs/INSTALL_PROFILES.md` |
| [Routing evaluation](../ROUTING_EVALUATION.md) | `docs/ROUTING_EVALUATION.md` |

## Start here

- [Quickstart: three commands](QUICKSTART.md)
- [Formal assurance (optional extension)](23_FORMAL_ASSURANCE.md) is in the **Evidence and Proofs** topic above; it is never a default mandate
- [Documentation hub](../README.md) lists non-runtime guides, standards, compliance matrices and tutorials
- [One real golden journey](../GOLDEN_JOURNEY.md) and its [executable fixture map](../../examples/golden-journey/README.md)
- [Installation profiles](../INSTALL_PROFILES.md)
- [Performance measurement method](../../PERFORMANCE.md) (input-size and token-proxy methodology)

No reader needs to read every numbered document. Read the topic entry for your stage and open the specific canonical contract only when the decision requires it.
