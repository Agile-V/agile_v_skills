# Optimization pilot status: OPT-00 + OPT-01 core pilot

Status record for the next implementation agent. Branch:
`feat/skill-performance-optimization` (created from the existing
`feat/formal-assurance-and-cleanup` working tree; `main` baseline commit
`833645ff96e2af4a87d49d560fd18a09984544fd`, repository version `3.11.0`).
All changes are uncommitted. This is a checkpoint, not a release or a
performance claim.

## Task / baseline / current state

- Baseline (HEAD `833645f`): suite 2,059 passed, 24 skipped; benchmarks
  108/108, 106/106, 16/16 reference agreement; all `--check` tools exit 0.
  Working tree also contains the earlier cleanup/formal-assurance workstream.
- Candidate after this pilot: suite 2,135 passed, 24 skipped; benchmarks
  108/108, 106/106, 16/16 unchanged agreement; all `--check` tools and
  `audit_inventory.py --strict` exit 0. Live behavioral evaluation is
  **NOT_EXECUTED** (no model/host access configured), so the candidate is
  **statically measured only, behaviourally unvalidated**.

## OPT-00 deliverables

- `tools/measure_skill_footprint.py` (v1.0, stdlib + repo test deps): reuses
  catalog/profile loaders and the real package builder. `--profile` reports
  generated package inventory (raw logical bytes vs ZIP bytes) separately from
  a *declared* stage load set (never "actual host loading"). `--load-set`
  accepts ordered read events (repeat reads, byte ranges) and reports unique
  file/loaded bytes vs cumulative bytes per class (metadata, skill_body,
  reference, tool_output, asset), rejects invalid/traversal/symlink/malformed
  ranges, never auto-traverses references. Token counts need a named installed
  adapter; otherwise `null` with reason.
- `tests/test_skill_footprint.py`: 24 tests (inventory coverage, repeat reads,
  deterministic ordering, stage/risk/conditional selection, missing/escaping/
  symlink references, malformed ranges, unknown/unavailable tokenizer, profile
  dependency resolution).
- Frozen behavioral protocol v1.0 (`tests/fixtures/skill_behavior/`):
  `cases.yaml` (12 development + 13 held-out, 6 families, rubric labels, held-out
  digest locked), `manifest.yaml`, `rubric.yaml`; `tools/eval_skill_behavior.py`
  (offline validator/scorer/paired summary, no model SDK) and
  `tests/test_skill_behavior.py`. Live evaluation marked
  `NOT_EXECUTED`.
- Compact baseline record and reproduce commands in `PERFORMANCE.md`; raw
  artifacts (context, baseline checks, package sizes, footprint JSONs) remain
  outside the distribution under the temp audit directory. CI runs footprint,
  protocol validation and the new tests.

## OPT-01 core pilot

`agile-v-core/SKILL.md` compacted from **13,630 bytes / 1,684 words / 130 lines**
(current working-tree entry; `main` was 12,655 bytes / 1,599 words) to
**7,987 bytes / 864 words / 77 lines** (version 1.13 -> 1.14, catalog synced,
`sections_index` in sync). All 14 directive IDs and meanings retained; one
5-step entry sequence; REQUIREMENTS.md/YAML agreement, frozen baseline, proposal-only
Evolve, independence floors, `NOT_AVAILABLE` and authority rules preserved; all
existing contract substrings retained. Background material moved one hop into
`agile-v-core/references/values-and-principles.md` (4,786 bytes) and
`agile-v-core/references/normative-index.md` (4,281 bytes), both packaged with
the core entry. Release manifest regenerated.

Declared default-path load sets (bytes, before -> after):

| Set | Files | Before | After | Reduction |
|---|---:|---:|---:|---:|
| initial (`agile-v-core`) | 1 | 13,630 | 7,987 | 41.4% |
| specify | 3 | 30,383 | 24,740 | 18.6% |
| plan | 2 | 21,830 | 16,187 | 25.9% |
| build | 3 | 34,523 | 28,880 | 16.3% |
| build + python | 4 | 57,783 | 52,140 | 9.8% |
| prove | 3 | 41,661 | 36,018 | 13.5% |
| release | 2 | 34,331 | 28,688 | 16.4% |
| operate | 2 | 26,801 | 21,158 | 21.1% |
| evolve | 2 | 19,584 | 13,941 | 28.8% |
| specify L3 (high_assurance) | 8 | 86,567 | 80,924 | 6.5% |

Median default-path reduction is below the 30% objective; only the always-loaded
core and the `evolve`/`plan` sets meet it because the 10-entry pack still holds
full-size retained role skills (OPT-03 target). Total package raw logical bytes
rose 241,667 -> 245,091 and ZIP 106,760 -> 109,205 because the two core
references are packaged (offline availability); declared load sets still shrink
because references are on-demand.

## Open findings / next batches

- Behavioral validation for the core pilot is pending live matched runs; do not
  mark validated or performance-improved without them.
- OPT-02 (domain build consolidation, Python pilot) not started.
- OPT-03 (execution/review/delivery skill pairs) not started; median reading
  reduction target remains unmet until then.
- A fresh independent reviewer has not reviewed the core pilot; record
  independence honestly when assigned.
