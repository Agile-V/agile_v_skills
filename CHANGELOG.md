# Changelog

All notable changes to this project will be documented in this file. Releases are managed by [Release Please](https://github.com/googleapis/release-please) from Conventional Commits.

## [4.0.0](https://github.com/Agile-V/agile_v_skills/compare/v3.12.0...v4.0.0) (2026-12-20)


### ⚠ BREAKING CHANGES

* raw checkout paths moved from <skill>/ to skills/<skill>/ and from domains/build-<skill>/ to skills/build-<skill>/. Installed Agent Skills and published package paths are unchanged.

### Features

* consolidate all skills into flat skills/&lt;name&gt;/ layout ([#57](https://github.com/Agile-V/agile_v_skills/issues/57)) ([04f96ff](https://github.com/Agile-V/agile_v_skills/commit/04f96ff9dec010bc117ddf89e81b816d89c90261))

## [3.12.0](https://github.com/Agile-V/agile_v_skills/compare/v3.11.0...v3.12.0) (2026-12-20)


### Features

* add formal assurance extension, compact core and ten-entry production pack ([#55](https://github.com/Agile-V/agile_v_skills/issues/55)) ([c6c86aa](https://github.com/Agile-V/agile_v_skills/commit/c6c86aaed6647ea9712ac80bc1b58ada9b6a0103))

## [3.11.0](https://github.com/Agile-V/agile_v_skills/compare/v3.10.0...v3.11.0) (2026-12-02)


### Features

* **bench:** extend AgileV-Bench with the v0.2 workflow corpus (S15) ([fc20ec9](https://github.com/Agile-V/agile_v_skills/commit/fc20ec91682f267f2b4f443fe233c31633fe650e))
* **extensions:** add declarative extensions and deterministic routing metadata (S13, S14) ([5d10062](https://github.com/Agile-V/agile_v_skills/commit/5d10062a9d76981bca31f3f9d5dae781f37abeb5))
* **operations:** add operational acceptance, cycle review and SSDF security mapping (S10-S12) ([b944ac9](https://github.com/Agile-V/agile_v_skills/commit/b944ac92615688bf946a9432a2f4cdccf9e2329c))
* **review:** add review lenses and bounded repair loops (S07, S08 contract) ([bdf7aae](https://github.com/Agile-V/agile_v_skills/commit/bdf7aae3b6b699923e2fffeeda5ebacfb2881fdc))
* **workflow:** add production route, state-aware status and workflow profile (S02, S03) ([afb247e](https://github.com/Agile-V/agile_v_skills/commit/afb247e3670787c8e9700d9ac3a13ca47c538c44))
* **workflow:** add scoped requirements, execution plans, Definition of Done and stage-aware trace (S04-S06, S09) ([dda950c](https://github.com/Agile-V/agile_v_skills/commit/dda950c074f24211f2009192d70117066812cebf))


### Bug Fixes

* close review findings across workflow semantics, checkers, skills, docs and CI ([#53](https://github.com/Agile-V/agile_v_skills/issues/53)) ([3555a96](https://github.com/Agile-V/agile_v_skills/commit/3555a96e8d897182cbfab7ae64e62caa2cf2e858))
* **contracts:** parse RFC 3339 date-times identically on every Python version ([#54](https://github.com/Agile-V/agile_v_skills/issues/54)) ([b1349e1](https://github.com/Agile-V/agile_v_skills/commit/b1349e1193d7ad4225f02ab3556f277f1f4182e6))

## [3.10.0](https://github.com/Agile-V/agile_v_skills/compare/v3.9.0...v3.10.0) (2026-10-05)


### Features

* add agile-v-adr skill for Architecture Decision Records ([#35](https://github.com/Agile-V/agile_v_skills/issues/35)) ([85ec71e](https://github.com/Agile-V/agile_v_skills/commit/85ec71e98d52d7c5c38a554023b1b369def3de86))
* **conformance:** add AgileV-Bench v0.1, runtime release verification and release integrity ([#47](https://github.com/Agile-V/agile_v_skills/issues/47)) ([c86485f](https://github.com/Agile-V/agile_v_skills/commit/c86485f5d969923fee6126fb6c83e5cfd43dffc5))
* **contracts:** add evidence adapter registry, delegation v2, context trust and telemetry contracts ([#45](https://github.com/Agile-V/agile_v_skills/issues/45)) ([0f58ff5](https://github.com/Agile-V/agile_v_skills/commit/0f58ff53127620b680b530756e9394626b6fb811))
* **gxp:** add draft GxP qualification profile (DQ/IQ/OQ/PQ) ([#40](https://github.com/Agile-V/agile_v_skills/issues/40)) ([f1d7efb](https://github.com/Agile-V/agile_v_skills/commit/f1d7efb5177f56f7cdd7d7930ca84fad873ddbbf))
* **packaging:** publish Agent Plugins 1.0 packages with capability composition ([#46](https://github.com/Agile-V/agile_v_skills/issues/46)) ([346bf55](https://github.com/Agile-V/agile_v_skills/commit/346bf5511dd70690808d5460b2c346c5ad2319a9))
* **skills:** add agile-v-human-oversight draft skill ([#39](https://github.com/Agile-V/agile_v_skills/issues/39)) ([dca43f0](https://github.com/Agile-V/agile_v_skills/commit/dca43f026b175ad9a0388d18b2c75701801ea3eb))
* **skills:** add agile-v-sop-adapter draft skill ([#37](https://github.com/Agile-V/agile_v_skills/issues/37)) ([5efc967](https://github.com/Agile-V/agile_v_skills/commit/5efc967f441ccdcf39362bc797e59870da09de44))
* **skills:** evidence admission, independence classes, and gate/waiver contracts (PR-S01-S13) ([#41](https://github.com/Agile-V/agile_v_skills/issues/41)) ([71a9c67](https://github.com/Agile-V/agile_v_skills/commit/71a9c67d6c7b00f5b4446ec749b4d49bcc51e9dc))


### Bug Fixes

* **ci:** quote runtime conformance NOT EXECUTED message ([#48](https://github.com/Agile-V/agile_v_skills/issues/48)) ([e5fbe84](https://github.com/Agile-V/agile_v_skills/commit/e5fbe84f2873022f4535fae1449fcac4a4b1886a))
* **contracts:** close admission trust gaps for issue 42 ([#43](https://github.com/Agile-V/agile_v_skills/issues/43)) ([982c1f6](https://github.com/Agile-V/agile_v_skills/commit/982c1f6435219f0fe83dcef485503f45a7e9717e))

## [3.9.0](https://github.com/Agile-V/agile_v_skills/compare/v3.8.1...v3.9.0) (2026-08-10)


### Features

* **skills:** harden repository contracts and releases ([#26](https://github.com/Agile-V/agile_v_skills/issues/26)) ([68ef557](https://github.com/Agile-V/agile_v_skills/commit/68ef557115988a3629cbfd9d0c46e98915977dd3))

### [3.8.1](https://github.com/Agile-V/agile_v_skills/compare/v3.8.0...v3.8.1) (2026-07-31)

## [3.8.0](https://github.com/Agile-V/agile_v_skills/compare/v3.7.1...v3.8.0) (2026-07-30)


### Features

* **skills:** implement agent assurance framework ([3b7f631](https://github.com/Agile-V/agile_v_skills/commit/3b7f631b4304e788df0dece5b8f5eaef43512169))

### [3.7.1](https://github.com/Agile-V/agile_v_skills/compare/v3.7.0...v3.7.1) (2026-07-30)

## [3.7.0](https://github.com/Agile-V/agile_v_skills/compare/v3.6.0...v3.7.0) (2026-07-29)


### Features

* **skills:** add agile-v-aibom skill and AI Influence Traceability ([61b5b86](https://github.com/Agile-V/agile_v_skills/commit/61b5b8650a1bcc0cbc0880c6c1c7d97d5b466cfd))


### Bug Fixes

* **skills:** add missing metadata.author to agile-v-control-matrix ([0ff893c](https://github.com/Agile-V/agile_v_skills/commit/0ff893cca3dbae0007cc6aec82b92d60e9123eb6))

## [3.6.0](https://github.com/Agile-V/agile_v_skills/compare/v3.5.0...v3.6.0) (2026-07-08)


### Features

* add agile-v-control-matrix skill and supporting artifacts ([33464e7](https://github.com/Agile-V/agile_v_skills/commit/33464e77aa61a8f029990906469a45fdeae84d67))
* **skills:** apply SkillOpt improvements across skill library ([3116e59](https://github.com/Agile-V/agile_v_skills/commit/3116e59be68ed02324f833b5aa119310be7bc8bd))

## [3.5.0](https://github.com/Agile-V/agile_v_skills/compare/v3.4.0...v3.5.0) (2026-07-08)


### Features

* add agile-v-control-matrix skill and supporting artifacts ([aaf2db8](https://github.com/Agile-V/agile_v_skills/commit/aaf2db8dc3f8ac2eec8719b0d71cd891053acfab))
* **control-matrix:** harden schema, fixtures, and tests ([ffc2cff](https://github.com/Agile-V/agile_v_skills/commit/ffc2cff6394ae083654a1a08cbf3bceb096bcbb0))

## [3.4.0](https://github.com/Agile-V/agile_v_skills/compare/v3.3.4...v3.4.0) (2026-07-08)


### Features

* add openwiki-agent companion skill for OpenWiki integration ([193a9fe](https://github.com/Agile-V/agile_v_skills/commit/193a9feea2a6bfa81bd3cce6aedbbe8c5446f072))
* add openwiki-agent companion skill for OpenWiki integration ([3a3dd1d](https://github.com/Agile-V/agile_v_skills/commit/3a3dd1d465fdb4beba3146f4d27537962ede29b4))
* **business:** add C-Suite and Business Track skills (resolves [#16](https://github.com/Agile-V/agile_v_skills/issues/16) conflict) ([e4ca220](https://github.com/Agile-V/agile_v_skills/commit/e4ca2208d4c51608e560b030aa87e7bb49be787f))
* **c-suite:** v2.0 token optimization with foundation layer ([5e06056](https://github.com/Agile-V/agile_v_skills/commit/5e06056d6d1a8556e897cfe6901b59f5ff678f7b))
* **skills:** add C-Suite orchestrator layer (chief-exec, chief-tech, chief-finance, chief-people, chief-ops) ([9dadf9e](https://github.com/Agile-V/agile_v_skills/commit/9dadf9eda8cb5f9e6c56ecc9cbea8eb43e4d19da))
* **skills:** add c-suite-update skill for periodic executive briefings ([09d51ef](https://github.com/Agile-V/agile_v_skills/commit/09d51ef99eff662f16bd7b31b6cc7a51edc37596))


### Bug Fixes

* **merge:** resolve conflict between main and m-josie:main (PR [#16](https://github.com/Agile-V/agile_v_skills/issues/16)) ([32d2b72](https://github.com/Agile-V/agile_v_skills/commit/32d2b7227903f9bd65f030ee8592940008ca77c4))

### [3.3.4](https://github.com/Agile-V/agile_v_skills/compare/v3.3.3...v3.3.4) (2026-06-21)

### [3.3.3](https://github.com/Agile-V/agile_v_skills/compare/v3.3.2...v3.3.3) (2026-06-21)

### [3.3.2](https://github.com/Agile-V/agile_v_skills/compare/v3.3.1...v3.3.2) (2026-06-05)


### Bug Fixes

* **P0:** Fix sync workflow, evidence language, and validation ([c3451d0](https://github.com/Agile-V/agile_v_skills/commit/c3451d07dd0cecb0bb06c32696d594c3ae683f40))

### [3.3.1](https://github.com/Agile-V/agile_v_skills/compare/v3.3.0...v3.3.1) (2026-06-01)

## [3.3.0](https://github.com/Agile-V/agile_v_skills/compare/v3.2.0...v3.3.0) (2026-05-26)


### Features

* enhance repository discoverability and appeal ([993b06d](https://github.com/Agile-V/agile_v_skills/commit/993b06d6acf5b9651f70405354a326c86ec53d8d))

## [3.2.0](https://github.com/Agile-V/agile_v_skills/compare/v3.1.0...v3.2.0) (2026-05-26)


### Features

* add Understand Anything integration — Phase 1 docs, skills, templates ([5b7a0df](https://github.com/Agile-V/agile_v_skills/commit/5b7a0df32cb8788de409a2e62642b39171b3600b))


### Bug Fixes

* resolve all H/M/L audit issues from code review ([4507de5](https://github.com/Agile-V/agile_v_skills/commit/4507de5eb0af186a123d20d630eba41d2ede85a9))

## [3.1.0](https://github.com/Agile-V/agile_v_skills/compare/v3.0.0...v3.1.0) (2026-05-25)


### Features

* integrate Karpathy Skills best practices for accessibility and distribution ([e150c42](https://github.com/Agile-V/agile_v_skills/commit/e150c42770d78cae620004a9076fb359f3e0113b))

## [3.0.0](https://github.com/Agile-V/agile_v_skills/compare/v2.0.1...v3.0.0) (2026-05-25)


### ⚠ BREAKING CHANGES

* Introduces new checklist requirements in feature briefs and evidence bundles

### Features

* Add agile-v-quality-gates skill for enhanced quality assurance ([c4ac524](https://github.com/Agile-V/agile_v_skills/commit/c4ac5242203d7d01054a750d50db1627940647dd))
* Add quality improvements based on comprehensive testing ([3d204dc](https://github.com/Agile-V/agile_v_skills/commit/3d204dc3cdb0435290ca1de867617103e894b3ff))

### [2.0.1](https://github.com/Agile-V/agile_v_skills/compare/v2.0.0...v2.0.1) (2026-05-22)

## [2.0.0](https://github.com/Agile-V/agile_v_skills/compare/v1.5.0...v2.0.0) (2026-05-22)


### ⚠ BREAKING CHANGES

* agile-v-core version 1.3 → 1.4 (SCOPE-V addition)

### Features

* add runtime schemas and templates ([e942f36](https://github.com/Agile-V/agile_v_skills/commit/e942f36ae028814b2ac77c9b6d0f3e20f137dfef))
* add SCOPE-V framework and build-agent-nestjs skill ([9eeb8f3](https://github.com/Agile-V/agile_v_skills/commit/9eeb8f3ce56884c335d64e65391682c4328ed6ea))
* Comprehensive domain skill enrichment and modernization ([f467a6e](https://github.com/Agile-V/agile_v_skills/commit/f467a6e5355850588a67dbddd097c5ea941cf526))

## 1.6.0 (2026-05-22)


### Features

* **agile-v-core:** Add SCOPE-V Task Execution Framework (Specify → Constrain → Orchestrate → Prove → Evolve → Verify)
* **skills:** Add build-agent-nestjs domain skill for NestJS backend development
  - Extends build-agent with NestJS architectural patterns
  - Dependency injection, API design, security, database, testing conventions
  - R0-R3 evidence requirements with NestJS-specific additions
  - SCOPE-V participation mapping
  - Upstream integration with Kadajett/agent-nestjs-skills
  - MIT license attribution preserved
* **skills:** Comprehensive enrichment of all domain build agents
  - build-agent-python: FastAPI/Flask/Django patterns, SQLAlchemy, security, testing (695 lines)
  - build-agent-js: React/Next.js/Node.js patterns, TypeScript, security, testing (900 lines)
  - build-agent-dart: Flutter/BLoC patterns, platform channels, testing (787 lines)
  - build-agent-embedded: MISRA-C, RTOS, safety standards (ISO 26262, IEC 61508), HIL/SIL testing (787 lines)
  - All include comprehensive Evidence Requirements (R0-R3) and domain-specific Halt Conditions
  - All include SCOPE-V participation and sections_index


### Changed

* **agile-v-core:** Version bumped to 1.4 (added SCOPE-V + sections_index)
* **SKILL_ROUTING_GUIDE.md:** Updated with all domain skill auto-trigger patterns
* **README.md:** Updated skills table with comprehensive domain skill descriptions
* **agile-v-compliance:** Added sections_index
* **agile-v-lifecycle:** Added sections_index
* **agile-v-pipeline:** Added sections_index


### Performance

* **skills:** Context optimization for domain skills (24.4% → 19.1% max usage)
  - Reduced code examples while maintaining quality
  - Consolidated framework coverage (primary detailed, others brief)
  - Streamlined explanations to concise bullet points
  - 100% preservation of Evidence Requirements, Halt Conditions, and security patterns
  - Result: 160KB+ remaining for user code and requirements


### Documentation

* Added NESTJS_INTEGRATION_PLAN_FINAL.md (implementation guide)
* Added STRUCTURE_REVIEW_AND_RECOMMENDATIONS.md (architecture analysis)
* Added docs/DOMAIN_SKILL_TEMPLATE.md (community contribution guide with optimization guidelines)
* Added test validation framework (9/9 tests passing)
* Added SKILLS_EFFECTIVENESS_REVIEW.md (comprehensive analysis)
* NOTICE.md in build-agent-nestjs for upstream attribution

## 1.5.0 (2026-02-27)


### Features

* add documentation skill ([31102ea](https://github.com/Agile-V/agile_v_skills/commit/31102ea9c0a582ef1dcce6a35f9901ddcbd1bf94))
* Add v1.5 Product Development Extensions ([43b3867](https://github.com/Agile-V/agile_v_skills/commit/43b3867897148faa6f4d8b638b74a38a40207c55))
* enhance skills ([5edae4e](https://github.com/Agile-V/agile_v_skills/commit/5edae4e7f7ffb0ca5ed75852562940e9a0b01bae))
* reduce context-window load, enable parallel runs ([cb5b943](https://github.com/Agile-V/agile_v_skills/commit/cb5b9436115a2fd7975e1598a066c1937f61df89))
* restructure repository for easier reference of each skill, update README.md ([fd1b32c](https://github.com/Agile-V/agile_v_skills/commit/fd1b32cd8ed1c445e3ce3b8f060bf88a22621a53))
* **skills:** add iteration lifecycle and document versioning (v1.3) ([f5d14aa](https://github.com/Agile-V/agile_v_skills/commit/f5d14aa45ee51029eda9e1f34b2cab6496a9ae54))
* **skills:** compliance hardening after ISO/GxP audit (v1.3) ([7b9d83f](https://github.com/Agile-V/agile_v_skills/commit/7b9d83f1253734c15abbc4187ccb1eec663b4b47))
* **skills:** integrate context engineering and orchestration patterns from GSD ([3e671e3](https://github.com/Agile-V/agile_v_skills/commit/3e671e3c107c4dc0aa4fa13b0e25fa806ed40f4e))
* **skills:** schematic-generator C2+ versioning; unify skill metadata version ([f3a1c0c](https://github.com/Agile-V/agile_v_skills/commit/f3a1c0ca7ae0a757326c7c5b38c1f39278a8c9b9))
