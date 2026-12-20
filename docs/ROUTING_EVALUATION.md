# Routing Evaluation

> **Status:** Static routing-metadata check and curated fixture corpus. **A live host/model routing evaluation has NOT EXECUTED.** No precision, recall, trigger-rate or token-consumption claim is made.

## What is tested

`catalog/skills.json` now carries routing metadata for the high-confusion
skills: readable `triggers`, explicit `negative_triggers`, a `handoff` target
and a deterministic `priority`. The catalog schema validates the shape; the
repository tests validate the semantics:

- every expected skill and acceptable alternative exists in the catalog;
- every `handoff` target exists;
- a positive prompt does not contain its own skill's negative trigger;
- the curated corpus (`tests/fixtures/routing/core_cases.yaml`) routes through
  the deterministic keyword router in `contracts/workflow.py`;
- every routing target is included in a stable installation package
  (`agile-v-production-delivery` for the ten default entries, or the
  `agile-v-regulated` / `agile-v-production-delivery-legacy` compatibility
  packages for conditional assurance roles), so a route does not lead to a
  skill that no stable package installs. Absorbed role references ship inside
  the ten default entries.

This is a **routing-metadata regression test**. It is not a live host/model
routing evaluation and it is not a measurement of how a model or host selects
skills in a live session.

## Corpus shape

| Kind | Cases | Purpose |
|---|---:|---|
| Positive | 14 | A clear request reaches the intended stage role |
| Hard negative | 5 | An adjacent role must not capture the request |
| Ambiguous | 2 | Two legitimate interpretations; alternatives are named |
| Compound | 3 | A multi-stage request names a primary route and alternatives |
| Out of scope | 1 | No specialist route; core clarifies the next step |

The corpus is intentionally small and curated. It is not held-out, not
balanced across all 49 skills, and not a substitute for a live evaluation.

## What a live evaluation requires

Before publishing live routing results, a harness must prove that it can
discover exactly the installed version:

1. A clean host environment with no competing global installation.
2. A unique canary skill that cannot be selected accidentally.
3. Recorded host, model and version, timeout semantics and evidence of the
   actual selected skill.
4. Repeated stochastic queries with reported precision, recall, confusion,
   sample counts and uncertainty.
5. Held-out prompts not used to tune the metadata.
6. Explicit reporting of unavailable hosts and failed runs; a broken harness is
   `INCONCLUSIVE`, not zero recall or perfect precision.

Target figures such as `>=0.9` precision and recall are proposed gates for a
future live evaluation, not results.

## Context footprint

The static loading footprint is reported separately from observed token usage.
`profiles/workflows/production-software.yaml` sets an initial mandatory-reading
target of 1,500 words for `agile-v-core`; that is a design target, not a
measured token count. Installed skills are progressively loaded by stage; the
`always_load` list means minimum instructions, not the whole package.

Risk floors, independent challenge and evidence requirements cannot be omitted
to meet a context budget. Measure with the method in [`PERFORMANCE.md`](../PERFORMANCE.md);
do not compare static reading estimates with observed provider usage without
labelling the difference.

## Behavioral evaluation protocol

A separate frozen behavioral corpus exists for future live model comparison:
`tests/fixtures/skill_behavior/` (protocol 1.0, 12 development and 13
held-out rubric-labelled cases across routing, requirements, build,
verification, release/operations and context/security) and the offline scorer
`tools/eval_skill_behavior.py`. **Live host/model evaluation is `NOT_EXECUTED`**;
the scorer validates records and computes counts only. This is evaluation
metadata, not a new assurance contract, and the 25 static routing cases above
remain unchanged.
