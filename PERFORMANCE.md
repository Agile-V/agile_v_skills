# Agile V Skills Measurement Guide

> Applies to the checked-out revision; its repository version is in [`package.json`](package.json).

This repository does not publish universal token, latency, quality-zone, throughput, or efficiency guarantees. Those values depend on the exact revision, selected files, tokenizer, model, agent runtime, tool behavior, context policy, project evidence, and cache state.

## What Can Be Measured Reproducibly

| Measure | Definition | Required report fields |
|---|---|---|
| Bytes | Raw UTF-8 byte count of each loaded file | commit/tag, path, byte count |
| Lines | Physical line count using one stated tool | commit/tag, path, tool/version, line count |
| Tokens | Tokens produced by a named tokenizer over exact file bytes | commit/tag, paths, tokenizer/model/version, per-file and total counts |
| Load set | Exact skill and supporting files supplied to an agent for one stage | profile, paths, inclusion order, full vs selected sections |
| Runtime | Wall-clock duration for a defined scenario | hardware, runtime/model, cache state, repetitions, raw samples |
| Outcome | Pass/fail against a versioned evaluation suite | suite revision, policy thresholds, results, failures, waivers |

File size is not model quality, execution speed, or task cost. A `sections_index` is navigation metadata; it does not prove that a host loads only selected sections. Referencing an artifact by path defers content loading but does not make project-scale context cost constant.

## Reproducible Procedure

1. Check out a clean, identified commit or tag and record `git rev-parse HEAD`.
2. Declare the profile and exact paths under measurement. Include supporting files such as C-Suite primitives if the runtime loads them.
3. Hash each input file and preserve the ordered path list.
4. Measure bytes and lines with stated tool versions.
5. For token counts, use the production model's documented tokenizer when available. Record tokenizer package, version, encoding, normalization, and special-token settings. If unavailable, label any estimate as an estimate and state the formula.
6. For runtime or quality comparisons, define a fixed task corpus, hardware/runtime, model parameters, tool permissions, cache state, and policy. Run enough repetitions to report raw samples plus median and spread.
7. Store commands, environment metadata, raw output, exclusions, and date with the report so another person can repeat it.

Example inventory commands on macOS/Linux:

```bash
git rev-parse HEAD
wc -c -l skills/agile-v-core/SKILL.md skills/requirement-architect/SKILL.md skills/logic-gatekeeper/SKILL.md
shasum -a 256 skills/agile-v-core/SKILL.md skills/requirement-architect/SKILL.md skills/logic-gatekeeper/SKILL.md
```

Tokenizer commands are intentionally not prescribed because this repository has no tokenizer dependency and model tokenization differs. Do not use a generic bytes-to-tokens ratio as measured data.

## Comparison Rules

- Compare identical task corpora and evidence obligations; do not compare a compact skill to an unspecified body of “equivalent documentation.”
- Separate prompt/input tokens, generated/output tokens, tool-return tokens, and persisted artifacts where the runtime exposes them.
- Report cold and warm cache runs separately.
- Treat parallel execution as a scheduling strategy, not an automatic speedup; dependencies, contention, edits, and rate limits can reduce or reverse gains.
- Publish negative and failed runs. Do not infer “zero information loss,” “peak quality,” or scalability from file compression alone.
- Re-run measurements after skill, profile, runtime, model, tokenizer, or evaluation-suite changes.

## Current Guidance

Load only the stage-relevant profile from [Installation Profiles](docs/INSTALL_PROFILES.md), pass durable evidence by path, and use fresh independent contexts where the lifecycle requires independence. These are context-management practices, not quantified performance claims.

## Baseline and frozen comparison protocol (OPT-00)

Measured before optimization on branch `feat/skill-performance-optimization` at
`main` commit `833645ff96e2af4a87d49d560fd18a09984544fd` (repository version
`3.11.0`, Python 3.14.6, pytest 9.1.1, jsonschema 4.26.0, PyYAML 6.0.3).
Raw evidence stayed outside the distribution (`git status --short`,
`git rev-parse HEAD`, package and test outputs); the table below is the compact
aggregate record. Counts are static input proxies and declared load sets, **not**
observed LLM tokens and **not** evidence of host loading.

Baseline checks: `pytest tests -q -rs` = **2,059 passed, 24 skipped**
(`tests/test_runtime_conformance.py`: external runtime not configured);
`tools/run_agilev_bench.py` 108/108, `tools/run_workflow_bench.py` 106/106,
`tools/run_formal_bench.py` 16/16, all `status_agreement` and
`reason_code_agreement` 1.0; every `--check` generator, `validate_benchmark`,
workflow profiles, extensions, plugin composition, release manifest and
`audit_inventory.py --strict` exited 0. Packages built outside the source tree:
`agile-v-production-delivery` ZIP 106,776 bytes (24 entries).

Reproduce:

```bash
python tools/measure_skill_footprint.py --profile agile-v-production-delivery --json
python tools/measure_skill_footprint.py --profile agile-v-production-delivery --stage build --domain python --json
python tools/measure_skill_footprint.py --load-set /tmp/actual-loads.json --json
python tools/eval_skill_behavior.py --validate --json
python tools/build_agent_plugins.py --out /tmp/agilev-packages --zip --include-preview
```

The tool reports the real generated package inventory separately from a
*declared* stage load set. The declared set resolves `always_load`, stage roles,
selected domain and explicit conditionals; it is not actual host loading.
`--load-set` accepts ordered read events (repeats and byte ranges), reports
unique-file, unique-loaded and cumulative bytes per classification, rejects
invalid paths, symlink escapes and malformed ranges, and never traverses
unlisted references. Token counts require a named installed tokenizer adapter;
otherwise they are `null` with a reason.

| Declared set | Files | Bytes | Entry body bytes | Skills |
|---|---:|---:|---:|---|
| initial (`agile-v-core` only) | 1 | 13,630 | 12,671 | `agile-v-core` |
| specify | 3 | 30,383 | 28,183 | core, requirement-architect, logic-gatekeeper |
| plan | 2 | 21,830 | 20,071 | core, agile-v-pipeline |
| build | 3 | 34,523 | 31,743 | core, build-agent, test-designer |
| build + `--domain python` | 4 | 57,783 | 54,444 | + build-agent-python (manual install, not in package) |
| prove | 3 | 41,661 | 38,814 | core, test-designer, red-team-verifier |
| release | 2 | 34,331 | 32,804 | core, release-manager |
| operate | 2 | 26,801 | 25,244 | core, observability-planner |
| evolve | 2 | 19,584 | 18,061 | core, agile-v-lifecycle |
| specify risk L3 (adds `high_assurance`) | 8 | 86,567 | 80,585 | + compliance, safety-engineer, control-matrix, quality-gates, behavioral |

Frozen behavioural protocol (version 1.0, `tests/fixtures/skill_behavior/`):
25 rubric-labelled scenarios (12 development, 13 held-out locked by digest)
covering routing, requirements, build, verification, release/operations and
context/security. `tools/eval_skill_behavior.py` is an offline scorer/validator
only; live host/model evaluation is **NOT_EXECUTED** (no model SDK or provider
access is configured). Required gate failures are critical criteria; missing,
timed-out and inconclusive runs never count as passes. Static reductions alone
are reported as static; no performance-improvement or live-behavioral claim is
made.


## OPT-01 core pilot result (static only)

`skills/agile-v-core/SKILL.md` was compacted from 13,630 bytes / 1,684 words to
7,987 bytes / 864 words (version 1.14), with extended material moved one hop
into packaged on-demand references (`skills/agile-v-core/references/values-and-principles.md`,
`skills/agile-v-core/references/normative-index.md`). All 14 directive IDs and mandatory
entry rules were retained.

| Declared set | Files | Before (bytes) | After (bytes) | Reduction |
|---|---:|---:|---:|---:|
| initial | 1 | 13,630 | 7,987 | 41.4% |
| specify | 3 | 30,383 | 24,740 | 18.6% |
| plan | 2 | 21,830 | 16,187 | 25.9% |
| build | 3 | 34,523 | 28,880 | 16.3% |
| build + `--domain python` | 4 | 57,783 | 52,140 | 9.8% |
| prove | 3 | 41,661 | 36,018 | 13.5% |
| release | 2 | 34,331 | 28,688 | 16.4% |
| operate | 2 | 26,801 | 21,158 | 21.1% |
| evolve | 2 | 19,584 | 13,941 | 28.8% |
| specify risk L3 | 8 | 86,567 | 80,924 | 6.5% |

Package inventory: raw logical bytes 245,091 (was 241,667), ZIP 109,205
(was 106,760); declared load sets shrink because the two core references are
on-demand and not part of the initial set. Suite 2,135 passed / 24 skipped;
reference benchmarks 108/108, 106/106, 16/16 unchanged; live behavioral
evaluation remains **NOT_EXECUTED** and the core candidate is behaviourally
unvalidated. Detailed handoff: `docs/history/OPT_PILOT_STATUS.md`.
