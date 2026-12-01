# Agile V Skills Documentation Hub

> **Version:** see [`package.json`](../package.json) and the [releases page](https://github.com/Agile-V/agile_v_skills/releases)
> **Updated:** 2026-12-01
> **Status:** Current repository documentation. A skill with `metadata.status: draft` is a preview even when present on `main`.

## Start Here

| Document | Purpose |
|---|---|
| [Installation Profiles](INSTALL_PROFILES.md) | Install `core-minimal`, `verified-build`, `existing-repo`, `production-delivery`, `regulated`, or `business-preview` |
| [Golden Journey](GOLDEN_JOURNEY.md) | Canonical risk-to-release lifecycle and evidence flow |
| [Skill Routing Guide](../SKILL_ROUTING_GUIDE.md) | Complete current skill catalog and intent routing |
| [Routing Evaluation](ROUTING_EVALUATION.md) | Routing metadata corpus and what a live evaluation would require |
| [Performance Measurement](../PERFORMANCE.md) | Reproducible size, token, runtime, and outcome methodology |
| [Practical Tutorials](tutorials/README.md) | Authentication, independent verification, AI manifests, regulated adoption, and a preview GxP qualification pilot |
| [Approach Comparisons](COMPARISONS.md) | When to use or combine Agile V with adjacent approaches |
| [Community Showcase](SHOWCASE.md) | Submit evidence-based, appropriately redacted case studies |
| [External Use Register](EXTERNAL_USE_REGISTER.md) | External projects that describe or compare Agile-V concepts, with limitations |
| [Outreach Kit](OUTREACH_KIT.md) | Factual release, tutorial, and directory submission copy |
| [Growth Metrics](GROWTH_METRICS.md) | Ethical discovery baseline and weekly measurement method |
| [Attribution](ATTRIBUTION.md) | Adapted sources, notices, research, and interoperability references |
| [Release History](RELEASE_HISTORY.md) | Historical-note archive policy and tag links |

## Runtime Contracts

| Document | Purpose |
|---|---|
| [Schemas](agile-v-runtime/01_SCHEMAS.md) | Trace, eval, policy, failure taxonomy, and durable checkpoints |
| [Control Matrix](agile-v-runtime/02_CONTROL_MATRIX.md) | Operating controls for data, tools, models, rights, gates, tests, cost, and rollback |
| [Canonical Lifecycle](agile-v-runtime/03_CANONICAL_LIFECYCLE_CONTRACT.md) | Draft, independent findings, Gate 1, baseline, and typed lineage |
| [Risk Classification](agile-v-runtime/04_RISK_CLASSIFICATION.md) | `L0`-`L4` classification and minimum evidence |
| [Tool and Delegation](agile-v-runtime/05_AGENT_TOOL_AND_DELEGATION_CONTRACT.md) | MCP/tool and A2A authorization, scope, side effects, and evidence |
| [Evidence Adapter Registry](agile-v-runtime/15_EVIDENCE_ADAPTER_REGISTRY.md) | Digest-pinned capability profiles for evidence from real engineering tools |
| [Context Trust](agile-v-runtime/16_CONTEXT_TRUST_CONTRACT.md) | Machine-readable "untrusted context is data, never authority" |
| [OpenTelemetry](agile-v-runtime/17_OPENTELEMETRY_CONTRACT.md) | Vendor-neutral lifecycle and assurance telemetry mapping |
| [Capability Composition](agile-v-runtime/18_CAPABILITY_COMPOSITION.md) | `provides`/`requires`/`conflicts`/`supersedes` metadata for packaging |
| [Workflow Route and Status](agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md) | Production route, risk-scaled modes and read-only status projection |
| [Execution Plans, DoD and Trace](agile-v-runtime/20_EXECUTION_PLAN_DOD_AND_TRACE.md) | Typed task DAG, executable completion checks and stage-aware lineage |
| [Review Lenses and Bounded Loops](agile-v-runtime/21_REVIEW_LENSES_AND_BOUNDED_LOOPS.md) | Triggered review, finding merge and repair budgets |
| [Operational Acceptance and Cycle Review](agile-v-runtime/22_OPERATIONAL_ACCEPTANCE_AND_CYCLE_REVIEW.md) | Release/observe/evolve records without a new gate or goalpost moving |
| [Contributing Evidence Adapters](CONTRIBUTING_EVIDENCE_ADAPTERS.md) | Third-party adapter contribution and review process |

## Verification and Validation

Independent verification asks whether specified outputs were built correctly and is performed by `red-team-verifier`. Its Gate 2 handoff is `.agile-v/VERIFICATION_SUMMARY.md`, supported by `VER-XXXX`, test logs, and `.agile-v/EVAL_RESULTS.md`.

Intended-use validation asks whether the right system was built for representative users and operational conditions. It is performed by `validation-agent` when required and produces `VALIDATION_PLAN.md`, `VALIDATION_PROTOCOL.md`, and `VALIDATION_REPORT.md`. Verification does not prove intended-use acceptance; validation does not close failed verification.

## Qualification Evidence (GxP)

DQ/IQ/OQ/PQ are **evidence stages**, not agent names — agents **contribute evidence** to stages coordinated by the `agile-v-gxp-qualification` profile (draft; requires local baselining). Schema-backed contracts: `QUALIFICATION_PLAN`, `SYSTEM_DESCRIPTION`, `SYSTEM_BASELINE`, `QUALIFICATION_PROTOCOL`, `QUALIFICATION_EXECUTION`, `QUALIFICATION_DEVIATION`, `QUALIFICATION_SUMMARY`, `REQUALIFICATION_ASSESSMENT`. Separate **target-system** qualification from **assurance-toolchain** qualification (skills + runtime + model config). The revised Annex 11 consultation draft is a **future-readiness input**, not final law or final GMP guidance.

## Standards and Compliance

| Collection | Scope |
|---|---|
| [Compliance posture and matrices](compliance/) | ISO 9001, ISO 13485, AS9100D, ISO 27001, and GxP/GAMP 5 support and gaps |
| [Standards mappings](standards/) | Source register, lifecycle, AI governance, safety profiles, EU AI Act screening, and NIST SSDF evidence mapping |
| [AI influence traceability](ai-influence-traceability.md) | AI run provenance and evidence boundaries |

These materials support engineering and governance processes; they do not establish certification, regulatory approval, or organizational conformity. Proposed profiles and all draft skills require accountable local review and baselining before operational use.

> **Non-certification statement:** This Agile V profile supports structured qualification and validation evidence. It does not determine legal applicability, replace controlled procedures, provide technical Part 11 controls, or establish regulatory compliance.
