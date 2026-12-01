# Capability Composition Metadata

**Contract version: 1.0.** Registry key `capability_composition`.

> **Normative for packaging.** Extends `catalog/skills.json` with optional `capabilities` per skill so that distribution profiles can be checked for composition errors. Capability metadata helps package composition; it does **not** prove that a runtime implements the behavior correctly. Runtime conformance remains separate ([runtime status](../../conformance/RUNTIME_STATUS.md)).

## Fields

```json
"capabilities": {
  "provides":   ["org.agile-v.verification.independent"],
  "requires":   ["org.agile-v.testing.design"],
  "conflicts":  [],
  "supersedes": [],
  "exclusive":  []
}
```

| Field | Rule |
|---|---|
| `provides` | Stable reverse-domain names (`org.agile-v.<area>.<name>`). Every released skill provides at least one; a name has exactly one provider in the catalog. |
| `requires` | Every `routing.prerequisites` entry is represented by requiring one of that prerequisite's provided capabilities. |
| `conflicts` | Capabilities that must not be present in the same package. |
| `supersedes` | Capabilities this skill replaces; a package must not contain both. |
| `exclusive` | Provided capabilities that at most one skill in a package may provide. |

## Build-time rejections (`tools/build_agent_plugins.py`)

Missing required capability; duplicate exclusive capability; direct conflict; stable profile depending on a capability provided only by draft skills; superseded capability present alongside its successor; unknown skill; unsatisfied prerequisite.

## Examples of capability names

`org.agile-v.requirements.baseline`, `org.agile-v.verification.independent`, `org.agile-v.validation.intended-use`, `org.agile-v.risk.classification`, `org.agile-v.evidence.admission`, `org.agile-v.ai-influence.inventory`, `org.agile-v.hardware.schematic`.

Manual skill installation remains supported; capability metadata is advisory for manual installs.

## Extension attachment points

A project may attach a versioned extension (`extensions/manifest.schema.json`)
for an evidence profile, review lens, DoD check, domain adapter, template or
router metadata. Extensions compose through the same capability vocabulary:

| Field | Rule |
|---|---|
| `provides` / `requires` | Reverse-domain capability names; a missing requirement is a composition error |
| `interface_range` | The extension declares the contract range it supports as space-separated comparators (`>=1.0 <2.0`) |
| `entry_path` + `digest` | Fully digest-pinned and confined to the extension directory |
| `activation` | Selected by trusted configuration outside candidate write authority |
| `grants_permissions` / `weaken_core_controls` / `executes_on_load` | Must be `false`; there is no override |
| `supported_risk_levels` | Declares applicability; it does not raise or lower a risk floor |
| `enforcement_claim` | One of the observed enforcement classes; it cannot be `runtime_checked`, `isolated_execution` or `protected_effect` |
| `tests` | Every `path::test_name` entry must resolve (`EXT_TEST_MISSING`) |
| `draft_dependencies` | Lists only skills whose status is draft |

An extension may strengthen a package; it may not replace a mandatory
independent role, remove required checks or bypass the baseline. Conflicting
controls are resolved by trusted policy, not first-match or last-wins
ambiguity. Generated portable host shims must remain traceable to canonical
source and digest. Validate with `python tools/check_extensions.py`; see
[Extensions](../../extensions/README.md).
