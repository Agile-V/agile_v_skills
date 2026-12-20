# Agile V Installation Profiles

> **Repository version:** see [`package.json`](../package.json) and the [releases page](https://github.com/Agile-V/agile_v_skills/releases)
> **Status:** Six stable profiles are generated as [Agent Plugins 1.0](https://agent-plugins.org/specification) packages (release assets publish the stable set; `agile-v-production-delivery` has been published since v3.11.0 and from v3.12.0 carries ten discoverable entries with absorbed `references/` modules; `agile-v-production-delivery-legacy` preserves the previous install set for one migration release; see below). The remaining profiles are documentation; copy each listed skill directory into a skill-discovery directory supported by your agent.

Use the smallest profile that meets the work's risk and lifecycle needs. Add one domain build agent from `skills/` (for example `skills/build-agent-python`) when implementation is in scope.

**Checkout layout (since v4.0.0):** every skill is a flat directory under `skills/<name>/SKILL.md` (earlier checkouts had role skills at the repository root and domain builders under `domains/`). Installed package layout (`<package>/skills/<name>/`) and all public skill IDs are unchanged; only raw repository paths moved.

| Profile | Use when | Skill directories |
|---|---|---|
| `core-minimal` | Requirements, review, or lifecycle guidance without implementation | `agile-v-core`, `requirement-architect`, `logic-gatekeeper` |
| `verified-build` | Building from an approved baseline with independently designed tests and independent verification | `agile-v-core`, `requirement-architect`, `logic-gatekeeper`, `build-agent`, `test-designer`, `red-team-verifier`, `agile-v-quality-gates` |
| `existing-repo` | Changing an existing codebase with impact and regression evidence | `core-minimal` + `system-understanding-agent`, `impact-analysis-agent`, `regression-selection-agent`, `graph-traceability-agent`, `diff-evidence-agent` + the build/verification skills from `verified-build` |
| `production-delivery` | **Recommended default** for a normal production software change: scoped requirements, execution plan, independent verification, release, operations and Evolve | Ten entries: `agile-v-core`, `requirement-architect`, `logic-gatekeeper`, `agile-v-pipeline`, `build-agent`, `test-designer`, `red-team-verifier`, `release-manager`, `observability-planner`, `agile-v-lifecycle`; absorbed `references/` cover discovery, UX, behavioral guardrails, control matrix, quality gates and the existing-repository modules. Add one domain build skill from `skills/`. Conditional roles remain installable from `regulated` or `agile-v-production-delivery-legacy` |
| `regulated` | L3/L4, safety-relevant, sensitive, regulated, or externally assured work | `verified-build` + `agile-v-compliance`, `agile-v-control-matrix`, `compliance-auditor`, `validation-agent`, `safety-engineer`, `threat-modeler`, `release-manager`, `observability-planner`; add preview `agile-v-aibom`, preview `agile-v-human-oversight` and preview `agile-v-gxp-qualification` only under an approved local policy |
| `business-preview` | Evaluating unreleased business and executive-governance contracts | `agile-v-core`, `c-suite-foundation`, relevant `chief-*` orchestrators, relevant functional skills (`venture-strategist`, `rd-innovator`, `gtm-executor`, `business-operations`), optionally `c-suite-update` |
| `gxp-lean-csa` **[Draft]** | Lower-risk, configurable, or well-understood software where approved local procedures permit a lean risk-based approach | `agile-v-core`, `agile-v-gxp-qualification`, `agile-v-control-matrix`, `agile-v-compliance`, `requirement-architect`, `logic-gatekeeper`, `test-designer`, `red-team-verifier`, `validation-agent`, `compliance-auditor`, `release-manager` |
| `gxp-standard` **[Draft]** | Regulated computerized systems requiring explicit DQ/IQ/OQ/PQ packaging | `gxp-lean-csa` + system description, qualification plan, DQ report, IQ/IOQ protocol+report, OQ protocol+report, PQ/intended-use plan+protocol+report, qualification summary, supplier suitability assessment, requalification strategy |
| `gxp-high-assurance` **[Draft]** | L4, safety-relevant, high data-integrity risk, externally assured, or critical operational systems | `gxp-standard` + independent quality approval, stronger role separation, signed/integrity-protected records (in the consuming environment), recovery demonstration, witnessed/independently reviewed critical executions, supplier/service-continuity evidence, periodic review + requalification evidence, reference fault-injection/seeded-defect challenge where feasible |

`business-preview` and any individually marked preview skill are not stable operational contracts. Review and baseline their outputs locally before relying on them.

## Install

### Preferred: Agent Plugin package

If your client supports Agent Plugins 1.0, install a release asset instead of copying directories:

| Package | Equivalent profile |
|---|---|
| `agile-v-core-<version>.zip` | `core-minimal` |
| `agile-v-verified-build-<version>.zip` | `verified-build` (add a domain build skill manually) |
| `agile-v-production-delivery-<version>.zip` | `production-delivery` ten-entry pack with absorbed `references/` (add one domain build skill from `skills/` manually; ten-entry form published from v3.12.0) |
| `agile-v-production-delivery-legacy-<version>.zip` | Pre-v3.12 production-delivery install set, retained for one migration release |
| `agile-v-regulated-<version>.zip` | `regulated` (released skills only; preview skills excluded) |
| `agile-v-embedded-<version>.zip` | `verified-build` + `build-agent-embedded`, `agile-v-behavioral`, `safety-engineer`, `schematic-generator` |

Verify downloads with `sha256sum --check SHA256SUMS`; each package's `AGILE_V_PACKAGE_MANIFEST.json` records source commit, path and digest per skill. Package integrity does not prove skill correctness or runtime enforcement. Packages are generated by `tools/build_agent_plugins.py` from `packaging/agent-plugins/profiles.yaml`; a preview package (`agile-v-regulated-preview`) can be built locally with `--include-preview`.

### Manual: copy skill directories

Choose a destination supported by your tool, for example `.claude/skills/`, `.cursor/skills/`, `.github/skills/`, `.agents/skills/`, or the corresponding user-level directory. From a checkout of this repository:

```bash
mkdir -p <skills-dir>
cp -R skills/agile-v-core skills/requirement-architect skills/logic-gatekeeper <skills-dir>/
```

For a verified Python build, extend that installation:

```bash
cp -R skills/build-agent skills/test-designer skills/red-team-verifier skills/agile-v-quality-gates <skills-dir>/
cp -R skills/build-agent-python <skills-dir>/
```

Replace `build-agent-python` with `build-agent-js`, `build-agent-nestjs`, `build-agent-dart`, or `build-agent-embedded` as appropriate. All skills are individual directories under `skills/`; copy the needed ones into the destination.

For the recommended production route, prefer the `agile-v-production-delivery` package (ten entries with absorbed `references/`). The minimal manual set is:

```bash
cp -R skills/agile-v-core skills/requirement-architect skills/logic-gatekeeper \
  skills/agile-v-pipeline skills/build-agent skills/test-designer \
  skills/red-team-verifier skills/release-manager \
  skills/observability-planner skills/agile-v-lifecycle <skills-dir>/
cp -R skills/build-agent-python <skills-dir>/   # or your domain
```

The pre-v3.12 manual set (including `discovery-analyst`, `agile-v-behavioral`, `agile-v-control-matrix`, `agile-v-quality-gates`, `threat-modeler`, `validation-agent`, `compliance-auditor` and the five existing-repository agents) remains available from the catalog and the `agile-v-production-delivery-legacy` compatibility package for one migration release.

#### Legacy role IDs in the standard pack

No public skill ID or install path is removed. The catalog `aliases` map resolves each absorbed legacy ID to its retained entry and generated on-demand module; authority and role boundaries do not change (a role reference is not an approval).

| Legacy ID still installable | Retained standard-pack entry | Absorbed module |
|---|---|---|
| `discovery-analyst` | `requirement-architect` | `skills/requirement-architect/references/discovery.md` |
| `ux-spec-author` | `requirement-architect` | `skills/requirement-architect/references/ux-spec.md` |
| `agile-v-behavioral` | `build-agent` | `skills/build-agent/references/behavioral-guardrails.md` |
| `agile-v-control-matrix` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/control-matrix.md` |
| `agile-v-quality-gates` | `red-team-verifier` | `skills/red-team-verifier/references/quality-gates.md` |
| `system-understanding-agent` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/brownfield/system-understanding.md` |
| `impact-analysis-agent` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/brownfield/impact-analysis.md` |
| `regression-selection-agent` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/brownfield/regression-selection.md` |
| `graph-traceability-agent` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/brownfield/graph-traceability.md` |
| `diff-evidence-agent` | `agile-v-pipeline` | `skills/agile-v-pipeline/references/brownfield/diff-evidence.md` |

Conditional and assurance roles (`threat-modeler`, `validation-agent`, `compliance-auditor`, `agile-v-compliance`, `safety-engineer`) are not absorbed into the ten entries; route them explicitly from policy or risk. `agile-v-product-owner`, `agile-v-adr` and `documentation-agent` stay separately installable opt-ins/legacy entries.

The workflow route and status contract is [Workflow Route and Status](agile-v-runtime/19_WORKFLOW_ROUTE_AND_STATUS.md). The control-matrix rules are absorbed as `skills/agile-v-pipeline/references/control-matrix.md` and apply at stage `plan`; when no matrix applies (L0 or trivial work), the repair-loop defaults apply and the status projection records `projection_source: manual`. Formal assurance is an optional extension ([23_FORMAL_ASSURANCE.md](agile-v-runtime/23_FORMAL_ASSURANCE.md)); it adds no required production skill. The conditional high-assurance skills (`agile-v-compliance`, `safety-engineer`) remain available through the `regulated` profile; installing the production package does not enable an approval or a production deployment.

## Verify Installation

Ask the agent to list or load `agile-v-core`, then request an ambiguous implementation. Correct behavior is to classify risk, request missing context, and persist requirements before synthesis. Skill discovery and invocation details are tool-specific; installation alone does not prove lifecycle conformance.

Proceed with the [Golden Journey](GOLDEN_JOURNEY.md) for the canonical end-to-end flow.
