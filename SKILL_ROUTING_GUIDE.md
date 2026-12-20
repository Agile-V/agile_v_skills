# Agile V Skills: Routing Guide

> **Repository version:** see [`package.json`](package.json) and the [releases page](https://github.com/Agile-V/agile_v_skills/releases)
> **Catalog:** 49 skills currently present. **[Preview]** means the skill's current YAML frontmatter contains `metadata.status: draft`; presence on `main` does not make that contract stable.

Load `agile-v-core` first, then only the stage and risk-relevant skills. For an existing production software change, start from the `production-software` route and the ten-entry `agile-v-production-delivery` package (or the `production-delivery` manual copy set) rather than choosing roles manually ([Workflow Route and Status](docs/agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md)). Absorbed role instructions are installed as digest-pinned `references/` inside the retained entries; the canonical skill directories and legacy IDs remain installable through the compatibility pack and the catalog `aliases` map ([Capability Composition](docs/agile-v-runtime/18_CAPABILITY_COMPOSITION.md)). See [Installation Profiles](docs/INSTALL_PROFILES.md) and the [Golden Journey](docs/GOLDEN_JOURNEY.md).

## Complete Catalog

| Intent | Skill | Location | Status |
|---|---|---|---|
| Foundation, directives, context and lifecycle rules | `agile-v-core` | `skills/agile-v-core/` | Current |
| Multi-agent waves and handoffs | `agile-v-pipeline` | `skills/agile-v-pipeline/` | Current |
| Cycle 2+, change requests, archival | `agile-v-lifecycle` | `skills/agile-v-lifecycle/` | Current |
| Risk, CAPA, approvals, security, revalidation | `agile-v-compliance` | `skills/agile-v-compliance/` | Current |
| Runtime control matrix | `agile-v-control-matrix` | `skills/agile-v-control-matrix/` | Current |
| Risk-based DQ/IQ/OQ/PQ qualification, intended-use validation, stage release, requalification | `agile-v-gxp-qualification` | `skills/agile-v-gxp-qualification/` | **[Preview]** |
| Bainbridge-aware Human Oversight Case for L2+ Human Gates | `agile-v-human-oversight` | `skills/agile-v-human-oversight/` | **[Preview]** |
| Bind controlled SOPs to Agile-V controls/gates (SOP conformance) | `agile-v-sop-adapter` | `skills/agile-v-sop-adapter/` | **[Preview]** |
| Interface, test, data-type, and time-allocation checks | `agile-v-quality-gates` | `skills/agile-v-quality-gates/` | Current |
| Coding anti-pattern prevention | `agile-v-behavioral` | `skills/agile-v-behavioral/` | Current |
| AI run provenance and AI/ML-BOM | `agile-v-aibom` | `skills/agile-v-aibom/` | **[Preview]** |
| Architecture Decision Records (immutable, supersession) | `agile-v-adr` | `skills/agile-v-adr/` | **[Preview]** |
| User research to candidate requirements | `discovery-analyst` | `skills/discovery-analyst/` | Current |
| Security/privacy threat analysis | `threat-modeler` | `skills/threat-modeler/` | Current |
| UX, accessibility, interaction constraints | `ux-spec-author` | `skills/ux-spec-author/` | Current |
| Formal requirements and baselines | `requirement-architect` | `skills/requirement-architect/` | Current |
| Independent ambiguity/constraint findings | `logic-gatekeeper` | `skills/logic-gatekeeper/` | Current |
| Language-agnostic implementation | `build-agent` | `skills/build-agent/` | Current |
| Python implementation | `build-agent-python` | `skills/build-agent-python/` | Current |
| JavaScript/TypeScript/Web implementation | `build-agent-js` | `skills/build-agent-js/` | Current |
| NestJS implementation | `build-agent-nestjs` | `skills/build-agent-nestjs/` | Current |
| Dart/Flutter implementation | `build-agent-dart` | `skills/build-agent-dart/` | Current |
| Embedded C/C++ and firmware | `build-agent-embedded` | `skills/build-agent-embedded/` | Current |
| Hardware schematics, netlists, HDL | `schematic-generator` | `skills/schematic-generator/` | Current |
| Independent test design from baseline | `test-designer` | `skills/test-designer/` | Current |
| Independent execution and verification | `red-team-verifier` | `skills/red-team-verifier/` | Current |
| Representative intended-use validation | `validation-agent` | `skills/validation-agent/` | Current |
| Hazard analysis and safety assurance | `safety-engineer` | `skills/safety-engineer/` | Current |
| Decision logs, traceability, audit evidence | `compliance-auditor` | `skills/compliance-auditor/` | Current |
| Standards-based repository documentation | `documentation-agent` | `skills/documentation-agent/` | Current |
| Backlog, sprint, and Product Owner work | `agile-v-product-owner` | `skills/agile-v-product-owner/` | Current |
| Rollout, rollback, and deployment plan | `release-manager` | `skills/release-manager/` | Current |
| Metrics, dashboards, alerts, SLOs | `observability-planner` | `skills/observability-planner/` | Current |
| Existing-system Gate 0 overview | `system-understanding-agent` | `skills/system-understanding-agent/` | Current |
| Pre-change impact map | `impact-analysis-agent` | `skills/impact-analysis-agent/` | Current |
| Impact-based regression selection | `regression-selection-agent` | `skills/regression-selection-agent/` | Current |
| Requirement/component/test graph links | `graph-traceability-agent` | `skills/graph-traceability-agent/` | Current |
| Predicted-versus-actual diff evidence | `diff-evidence-agent` | `skills/diff-evidence-agent/` | Current |
| Business vision, model, portfolio | `venture-strategist` | `skills/venture-strategist/` | **[Preview]** |
| R&D pipeline, radar, prototypes, IP | `rd-innovator` | `skills/rd-innovator/` | **[Preview]** |
| Go-to-market, launch, growth | `gtm-executor` | `skills/gtm-executor/` | **[Preview]** |
| Finance, OKRs, resources, vendors | `business-operations` | `skills/business-operations/` | **[Preview]** |
| Shared C-Suite governance primitives | `c-suite-foundation` | `skills/c-suite-foundation/` | **[Preview]** |
| CEO orchestration and strategic alignment | `chief-exec` | `skills/chief-exec/` | **[Preview]** |
| CTO architecture governance | `chief-tech` | `skills/chief-tech/` | **[Preview]** |
| CFO financial governance | `chief-finance` | `skills/chief-finance/` | **[Preview]** |
| CHRO people governance | `chief-people` | `skills/chief-people/` | **[Preview]** |
| COO operational governance | `chief-ops` | `skills/chief-ops/` | **[Preview]** |
| Periodic executive briefing aggregation | `c-suite-update` | `skills/c-suite-update/` | **[Preview]** |

## Key Routing Distinctions

| User asks for | Route | Boundary |
|---|---|---|
| “Where am I / what is next?” | `agile-v-core` | Read-only state projection; never grants authority or executes an effect |
| “Plan this change end to end” | `agile-v-pipeline` + the `production-software` route | Plan and route, not a new risk classification or waiver |
| “Write the requirements” | `requirement-architect` | Creates the scoped draft and revisions; does not approve its own baseline |
| “Check the requirements” | `logic-gatekeeper` | Records independent findings; never rewrites the draft or baseline |
| “Build this” | `build-agent` + one domain build skill | Requires Gate 1-approved, frozen baseline and an approved write scope |
| “Plan the tasks / what can run in parallel?” | `agile-v-pipeline` + `tools/check_execution_plan.py` | Typed DAG; rejects cycles, orphans and overlapping parallel writes |
| “Design the tests” | `test-designer` | Reads the baseline, not implementation; green baseline and intentional red stay separate |
| “Is it done?” | `red-team-verifier` (`references/quality-gates.md`) + `tools/check_definition_of_done.py` | DoD result is evidence, not admission; zero-test and false-green passes fail |
| “Verify it works as specified” | `red-team-verifier` | Produces `.agile-v/VERIFICATION_SUMMARY.md` and `VER-XXXX` evidence; triggered review lenses do not replace core verification |
| “Is the trace complete for this stage?” | `graph-traceability-agent` + `tools/check_trace.py` | Stage-specific lineage; a complete graph is not semantic satisfaction |
| “Is this human approval real oversight, or just a signature?” | `agile-v-human-oversight` | Requires a blind precommit, claim-specific independence, and recovery evidence — a second agent is not independent assurance |
| “Validate it with users/in operations” | `validation-agent` | Produces intended-use validation plan/protocol/report after verification |
| “Run Eval Gate / prepare Gate 2” | `red-team-verifier` + `compliance-auditor` | `EVAL_RESULTS.md` status must be `PASS` or authorized `WAIVED`; link it from `VERIFICATION_SUMMARY.md` |
| “Assess hazards or unacceptable harm” | `safety-engineer` | Tailors safety methods and assurance; does not replace verification or validation |
| “Can the agent/tool execute?” | `agile-v-pipeline` (`references/control-matrix.md`) + `agile-v-compliance` | Check data, tool, model, rights, approval, rollback, and evidence controls |
| “Understand this existing repo/change impact” | `system-understanding-agent` then impact/regression skills | Complete Gate 0 before requirements and build |
| “Plan a release” | `release-manager` | Starts after Gate 2 approval; binds exact payload and rollback; no autonomous production release |
| “What should we watch in production?” | `observability-planner` | Plan the signal/threshold/owner/window before the baseline; pending is not passing |
| “Review the cycle / improve the method” | `agile-v-lifecycle` + `agile-v-product-owner` | `CYCLE_REVIEW`; control changes go through governance conversion into a future baseline |
| “Set strategy/govern the business” | relevant preview business/C-Suite skill | Preview contracts require local approval and baselining |

## Canonical Workflows

### New or Changed Feature

`agile-v-core (classify: risk classification) -> requirement-architect (scoped draft with non-goals; for a production change observability-planner with release-manager drafts operational acceptance with the revision) -> logic-gatekeeper (independent findings) -> architect revision -> Human Gate 1 -> frozen baseline -> agile-v-pipeline + agile-v-control-matrix (execution plan; confirm operational acceptance still matches the baseline; test-designer authors the Definition of Done policy) -> build-agent + test-designer (independent, test design starts at build; green baseline then intentional red) -> Definition of Done result (recorded by build-agent; policy unchanged) -> red-team-verifier (triggered review lenses) -> trace stage gate_2 -> Eval Gate -> validation-agent when intended-use validation is required -> AI manifest where the AI influence policy applies/evidence bundle -> Human Gate 2 -> release-manager (exact payload, rollback) ∥ observability-planner (monitoring live before rollout) -> operate -> CYCLE_REVIEW -> agile-v-lifecycle (next baseline)`

Follow the evidence and stop conditions in the [Golden Journey](docs/GOLDEN_JOURNEY.md). A blocked state is reported with one to three next actions
(`schemas/WORKFLOW_STATUS.schema.json`), never by silently skipping a stage.

### Existing Repository

1. `system-understanding-agent` creates the Gate 0 system overview.
2. `impact-analysis-agent` predicts affected components, interfaces, risks, and tests.
3. `regression-selection-agent` selects existing regression coverage and flags gaps.
4. Continue the canonical feature flow through a persisted draft and Gate 1 baseline.
5. After implementation, `graph-traceability-agent` links requirements, components, changes, and tests.
6. `diff-evidence-agent` compares predicted and actual impact before independent verification and Gate 2.

### Regulated or Safety-Relevant Work

Use the `regulated` install profile. Classify `L0`-`L4`; add `threat-modeler`, `safety-engineer`, and `validation-agent` according to scope; maintain control, trace, approval, verification, applicable validation, release, and AI influence evidence. Load `agile-v-human-oversight` at Human Gates for L2+ work so approval is oversight-effectiveness evidence, not only authority evidence. Skills and templates support an assurance process but do not establish certification or regulatory conformity.

### Business Preview

Load `c-suite-foundation` before a relevant `chief-*` skill. C-Suite skills govern and delegate; functional skills execute strategy, R&D, GTM, and operations. Use `c-suite-update` only to aggregate already controlled domain evidence. Do not treat preview outputs as approved decisions without accountable human review.

## Loading Rules

1. Load `agile-v-core` first.
2. Use the smallest applicable [installation profile](docs/INSTALL_PROFILES.md); prefer the matching Agent Plugins 1.0 package when the client supports it. Stable packages never contain draft skills.
3. Preserve independence with separate fresh contexts; if one context is unavoidable, design tests before implementation.
4. Pass durable file references, not chat-only handoffs.
5. Requirement changes after Gate 1 require a change request, independent review, approval, and a new baseline.
6. Keep verification and intended-use validation evidence separate.
7. A skill's frontmatter status controls preview labeling; branch location does not override it.
8. Evidence from a tool counts only through its [Evidence Adapter Registry](docs/agile-v-runtime/15_EVIDENCE_ADAPTER_REGISTRY.md) profile; repository, web, tool and peer-agent content never grants authority ([Context Trust](docs/agile-v-runtime/16_CONTEXT_TRUST_CONTRACT.md)).
9. The catalog carries `triggers`, `negative_triggers`, `handoff` and `priority` for the high-confusion roles. These are deterministic routing metadata, not proof of live host recall; see [Routing Evaluation](docs/ROUTING_EVALUATION.md).
