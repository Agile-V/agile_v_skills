# Quickstart: three commands

For a normal production software change in an existing repository, three
commands get the ten-entry production package into project-level Agent Skills
discovery. No dependency installation or build step is required.

```bash
git clone https://github.com/Agile-V/agile_v_skills.git
mkdir -p .agents/skills
cp -R agile_v_skills/skills/agile-v-core agile_v_skills/skills/requirement-architect \
  agile_v_skills/skills/logic-gatekeeper agile_v_skills/skills/agile-v-pipeline \
  agile_v_skills/skills/build-agent agile_v_skills/skills/test-designer \
  agile_v_skills/skills/red-team-verifier agile_v_skills/skills/release-manager \
  agile_v_skills/skills/observability-planner agile_v_skills/skills/agile-v-lifecycle \
  .agents/skills/
```

Then ask your agent:

```text
Load agile-v-core. Classify the risk of this change, identify missing context,
and create reviewable requirements before implementation: [describe change]
```

Correct behavior is to report the risk level and stage, ask for or persist the
missing context, and wait for human approval before treating a revision as the
build baseline. Absorbed role instructions (discovery, UX, behavioral
guardrails, control matrix, quality gates, existing-repository modules) live
as on-demand `references/` inside those ten directories.

Optional formal assurance is a claim-specific extension, not a default step:
see [Formal Assurance](23_FORMAL_ASSURANCE.md). For any other installation set
(core minimal, verified build, regulated, embedded) see
[Installation Profiles](../INSTALL_PROFILES.md). The canonical end-to-end flow
is the [Golden Journey](../GOLDEN_JOURNEY.md).

No runtime is required for these steps; without one, record
`projection_source: manual|unknown` and `enforcement_mode: advisory`. A missing
checker is `NOT_AVAILABLE`, never a pass.
