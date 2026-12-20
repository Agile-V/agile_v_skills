# C0 inventory baseline (reference)

Recorded before cleanup edits on branch `feat/formal-assurance-and-cleanup` from
`main` at `833645ff96e2af4a87d49d560fd18a09984544fd` (repository version
`3.11.0`; runtime baseline `54eaa5451fcbfe9fa1c59355584deddbf7cef342` was not
modified by this work). This is a historical measurement record, not a current
claim or an implemented control. Counts are static input bytes and entry counts,
**not measured LLM tokens**; reference-semantics results are not runtime
conformance.

| Measure | Baseline (v3.11.0) |
|---|---|
| Tracked files / bytes | 704 / 4,010,062 (non-hidden root directories: 57) |
| Catalog | 49 skills (33 released, 16 draft), no aliases |
| Schemas | 47 |
| Evidence-source profiles | 15 (catalog adapters 15; property profiles 8) |
| `agile-v-production-delivery` discoverable entries | 22 |
| `agile-v-production-delivery` packaged skill bytes (input files, original builder) | 234,300 |
| `agile-v-production-delivery` packaged bytes after excluding skill-internal test/example dirs | 224,819 |
| `agile-v-production-delivery` entry `SKILL.md` words | 28,685 |
| Benchmark corpora | v0.1: 108 cases (100% reference agreement); v0.2: 106 cases (100% reference agreement) |
| Test suite | 1,955 passed, 24 skipped (`rfc3339-validator` installed in local `.venv`) |

Baseline commands: `.venv/bin/python -m pytest tests -q`;
`.venv/bin/python tools/run_agilev_bench.py`;
`.venv/bin/python tools/run_workflow_bench.py`;
`.venv/bin/python tools/build_agent_plugins.py --out <temp> --zip --commit 833645f...`;
`.venv/bin/python tools/audit_inventory.py --json --out <temp>/baseline.json`.

After cleanup (same measurement, including the added formal-assurance notes in
retained skills): the standard pack has 10 discoverable entries, 205,938
packaged skill bytes including 89,763 bytes of generated on-demand
`references/`, and 116,175 bytes of entry files (48.3% below the 224,819
post-exclusion comparable baseline; 50.4% below the original 234,300 full-tree
baseline). Entry `SKILL.md` words are 15,353 (46.5% lower); total words
including all on-demand references are 27,523 (4.1% lower than the old pack's
entry words alone). Total packaged-byte reduction including references is 8.4%
against the 224,819 comparable basis (12.1% against 234,300), below the plan's
25% objective; the objective was not met by removing verification or
independent role guidance, and the shortfall is recorded rather than hidden.
The legacy compatibility pack keeps the previous 22-entry install set.

Archived plan: [agile_v_skills_concrete_implementation_plan.md](agile_v_skills_concrete_implementation_plan.md).
