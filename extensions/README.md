# Agile-V Extensions

Extensions are versioned, declarative attachment points for an Agile-V
package. They let a project add an evidence profile, review lens, DoD check,
domain adapter, template or router metadata **without forking the method**.

An extension is not a second skill registry and it is not a way to relax the
method. The manifest contract (`manifest.schema.json`) and
`contracts/workflow.py::extension_manifest_findings` reject an extension that:

- grants permissions or increases authority;
- weakens or removes a mandatory core control;
- executes code on load;
- escapes its own directory with `entry_path`;
- declares a digest that does not match the exact entry file;
- depends on a draft skill without an approved preview decision;
- omits tests, an owner, an activation condition or a trusted configuration
  reference.

## Layout

```text
extensions/
  my-extension/
    extension.yaml      # schema_version "1.0" + extension object
    <entry file>        # reviewed content, digest-pinned by extension.yaml
```

Validate every manifest:

```bash
python tools/check_extensions.py
python tools/check_extensions.py --file extensions/my-extension/extension.yaml --json
```

Validation is static. It does not import the extension and does not prove that
a runtime enforces anything the extension claims. A runtime that executes an
external adapter needs its own trust review and sandbox.

## Adding an extension

1. Choose a `kind` from `evidence_profile`, `review_lens`, `dod_check`,
   `domain_profile`, `template` or `router_metadata`.
2. Declare the exact interface range (space-separated comparators, e.g.
   `>=1.0 <2.0`) and the capabilities it provides and requires.
3. Pin the entry file with a full `sha256` digest.
4. State the activation condition and the trusted configuration outside
   candidate write authority that selects it.
5. Keep `grants_permissions`, `weaken_core_controls` and `executes_on_load`
   false. There is no override flag.
6. Add tests. An extension without a test reference is rejected, and every
   `path::test_name` entry must resolve (`EXT_TEST_MISSING`). An
   `enforcement_claim` cannot be `runtime_checked`, `isolated_execution` or
   `protected_effect`; `draft_dependencies` lists only draft skills.
7. Run the checker and the normal test suite.
