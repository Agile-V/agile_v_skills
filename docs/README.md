# Agile V Skills Documentation Hub

> **Version:** see [`package.json`](../package.json) and the [releases page](https://github.com/Agile-V/agile_v_skills/releases)
> **Updated:** 2026-12-20
> **Status:** Current repository documentation. A skill with `metadata.status: draft` is a preview even when present on `main`.

## Start Here

| Document | Purpose |
|---|---|
| [Installation Profiles](INSTALL_PROFILES.md) | Install `core-minimal`, `verified-build`, `existing-repo`, `production-delivery` (ten entries with absorbed `references/`), `regulated`, or `business-preview` |
| [Golden Journey](GOLDEN_JOURNEY.md) | Canonical risk-to-release lifecycle and evidence flow |
| [Runtime quickstart](agile-v-runtime/QUICKSTART.md) | Three-command setup for the ten-entry production package |
| [Skill Routing Guide](../SKILL_ROUTING_GUIDE.md) | Complete current skill catalog and intent routing |
| [Routing Evaluation](ROUTING_EVALUATION.md) | Routing metadata corpus and what a live evaluation would require |
| [Performance Measurement](../PERFORMANCE.md) | Reproducible size, token, runtime, and outcome methodology; static baseline and core pilot results |
| [Practical Tutorials](tutorials/README.md) | Authentication, independent verification, AI manifests, regulated adoption, and a preview GxP qualification pilot |
| [Approach Comparisons](COMPARISONS.md) | When to use or combine Agile V with adjacent approaches |
| [Community Showcase](SHOWCASE.md) | Submit evidence-based, appropriately redacted case studies |
| [External Use Register](EXTERNAL_USE_REGISTER.md) | External projects that describe or compare Agile-V concepts, with limitations |
| [Outreach Kit](OUTREACH_KIT.md) | Factual release, tutorial, and directory submission copy |
| [Growth Metrics](GROWTH_METRICS.md) | Ethical discovery baseline and weekly measurement method |
| [Attribution](ATTRIBUTION.md) | Adapted sources, notices, research, and interoperability references |
| [Release History](RELEASE_HISTORY.md) | Historical-note archive policy and tag links |
| [Historical plans](history/README.md) | Completed implementation plans retained for evidence (not current controls) |

## Runtime Contracts

The numbered runtime contracts live in [`agile-v-runtime/`](agile-v-runtime/README.md).
That directory's [navigation index](agile-v-runtime/README.md) is the single
index: it groups every canonical document into six reading topics. Do not read
the whole numbered series; open the topic for your stage.

| Topic | What it covers | Start here |
|---|---|---|
| Lifecycle and requirements | Canonical states, risk levels `L0`-`L4`, scoped requirements and frozen baseline | [Lifecycle and requirements](agile-v-runtime/README.md#lifecycle-and-requirements) |
| Planning and execution | Control matrix, execution plans, Definition of Done, status projection, bounded loops | [Planning and execution](agile-v-runtime/README.md#planning-and-execution) |
| Evidence and proofs | Evidence admission, adapter registry, trusted context, formal assurance, qualification evidence | [Evidence and proofs](agile-v-runtime/README.md#evidence-and-proofs) |
| Authority and gates | Independence classes, exceptions and waivers, risk assessment and approvals | [Authority and gates](agile-v-runtime/README.md#authority-and-gates) |
| Operations and evolve | Operational acceptance, cycle review, governance conversion, context trust, telemetry and delegation | [Operations and evolve](agile-v-runtime/README.md#operations-and-evolve) |
| Extensions and conformance | Capability composition, extensions, graduation policy, routing evaluation and conformance | [Extensions and conformance](agile-v-runtime/README.md#extensions-and-conformance) |

Start with the [three-command quickstart](agile-v-runtime/QUICKSTART.md) and the
[Golden Journey](GOLDEN_JOURNEY.md). Optional formal assurance is one
claim-specific extension, never a default mandate
([contract 23](agile-v-runtime/23_FORMAL_ASSURANCE.md)). Completed historical
plans live in [`history/`](history/README.md); a plan is not an implemented
control.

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
