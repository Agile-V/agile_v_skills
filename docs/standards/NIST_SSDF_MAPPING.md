# NIST SSDF Evidence Mapping

> **Status:** Informational mapping. **Not** a certification, conformity
> assessment, implementation claim or complete coverage of NIST SP 800-218.
> **Checked:** 2026-12-01 against the public NIST publication pages.
> **Sources:** [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final)
> and [NIST SP 800-218A](https://csrc.nist.gov/pubs/sp/800/218/a/final).

## Why map at all

NIST SP 800-218 (SSDF) is a voluntary framework of secure-software practices.
An Agile-V package can produce evidence that supports some practices, but the
presence of a file or a skill is not proof that an organization performs the
practice. This mapping says where Agile-V artifacts **can support** a practice,
and what remains a consuming-organization or runtime responsibility.

The mapping was written from the public practice structure, not copied from
another project. Verify the current NIST text before asserting practice-level
coverage. Applicability is decided by the local quality, security and
regulatory profile.

## Mapping (SP 800-218)

| Practice | Agile-V artifact that can support it | Limit |
|---|---|---|
| PO.1 — Define security requirements for software development | `REQUIREMENTS` v2 scope/non-goals; `threat-modeler` candidate requirements; `logic-gatekeeper` findings | The organization must define and approve applicable security requirements |
| PO.2 — Implement roles and responsibilities | Independence classes (`I0`-`I4`), Red Team Protocol, Gate 1/Gate 2 approval records | A role name is not authenticated authority; approvals require durable records |
| PO.3 — Implement supporting toolchains | `catalog/skills.json`, Agent Plugins packaging, evidence adapter registry, deterministic checkers, CI conformance | Toolchain installation and protected configuration are runtime/CI responsibilities |
| PO.4 — Define and use criteria for software security checks | `POLICY`, `CONTROL_MATRIX`, `DEFINITION_OF_DONE`, gate receipts, risk floors | Criteria must be selected and operated locally; a policy file alone is not enforcement |
| PO.5 — Implement and maintain secure environments | Control matrix, tool/delegation contract, context trust, isolated execution classes | Isolation, credential separation and network boundaries are runtime responsibilities |
| PS.1 — Protect all forms of code from unauthorized access and tampering | Git commit identity, baseline digests, typed lineage; protected effect boundary specified only (no adapter in this repository, see `conformance/RUNTIME_STATUS.md`) | Branch protection and forge permissions are external controls |
| PS.2 — Provide a mechanism for verifying software release integrity | Sigstore/container evidence profiles, release manifest, artifact digests, gate receipt | A signature proves identity/integrity for its subject, not correctness |
| PS.3 — Archive and protect each software release | Release manifest, release history, immutable `.agile-v/cycles/` archives | Retention, custody and media protection are organizational |
| PW.1 — Design software to meet security requirements and mitigate risks | Threat model, risk assessment v2, safety-engineer analysis, review lenses | Design review still requires qualified reviewers |
| PW.2 — Review the software design against security requirements and risk | `logic-gatekeeper`, architecture/interface lens, design review records | A checklist does not replace engineering judgment |
| PW.3 — Verify third-party software | SBOM/ML-BOM, dependency review, evidence adapter registry, supply-chain release record | Component vulnerability data is time-bound |
| PW.4 — Reuse existing, well-secured software where feasible | Capability composition, standardized skills, package profiles | Reuse does not transfer assurance automatically |
| PW.5 — Create source code using secure coding practices | `build-agent` secure-coding rules, `agile-v-behavioral`, review findings | Code review and training remain organizational |
| PW.6 — Configure build/compilation to improve executable security | Build manifest, toolchain identity, reproducibility record | Compiler flags and build infrastructure are project-specific |
| PW.7 — Review and analyze code to identify mistakes | `red-team-verifier`, triggered code/security lenses, static-analysis evidence profiles | Findings must be triaged by a competent reviewer |
| PW.8 — Test executable code to identify mistakes | `test-designer`, `DEFINITION_OF_DONE_RESULT`, evidence admission, false-green checks | Test sufficiency is not proven by a passing result |
| PW.9 — Configure software to have secure settings by default | Control matrix, configuration baseline, secure-default review question | Deployment configuration is runtime-owned |
| RV.1 — Identify and confirm vulnerabilities on an ongoing basis | Observability plan, scanner adapters, incident records | Continuous monitoring and disclosure channels are organizational |
| RV.2 — Assess, prioritize and remediate vulnerabilities | Risk register, CAPA, exception/waiver contract, change requests | Prioritization follows local risk authority |
| RV.3 — Analyze vulnerabilities to identify root causes | Incident/CAPA root cause, governance conversion, `CYCLE_REVIEW` | A root-cause hypothesis is not a confirmed cause |

## SP 800-218A (generative AI and dual-use foundation models)

Apply SP 800-218A only where its scope is applicable. Agile-V can support the
AI-relevant subset through:

- AI influence inventory and AI/ML-BOM (`agile-v-aibom`, draft);
- model/runtime/tool/context provenance (`AI_RUN_MANIFEST`, context trust);
- model and dependency change detection with change-aware revalidation;
- adversarial prompt-injection, excessive-agency, tool-abuse and supply-chain
  tests (`test-designer`, `red-team-verifier`);
- scoped delegation and tool authorization (`AGENT_DELEGATION_RECORD.v2`,
  `AGENT_TOOL_RECORD`);
- human oversight and residual-risk records for higher-risk work.

These are evidence sources. They do not establish that an AI system is safe,
lawful or conformant, and SP 800-218A is not a certification scheme.

## How to use this mapping

1. Record the source ID (`SRC-SEC-01` / `SRC-SEC-02`), URL, access date and
   reviewer in the project evidence bundle.
2. Select the practices applicable to the project and local profile.
3. For each selected practice, name the exact Agile-V record and the external
   control that completes it.
4. Report gaps as gaps. Do not convert a mapped practice into a "compliant"
   claim.
5. Re-check the mapping when NIST publishes a revision or when the project's
   scope changes.
