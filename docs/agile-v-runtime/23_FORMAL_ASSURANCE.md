# Formal Assurance (optional extension)

**Contract version: 1.0.** Registry keys `formal_assurance` and `formal_proof_evidence`.

> **Normative for the optional formal-assurance extension.** Formal proof
> supplements Gates 1 and 2, the frozen baseline, typed traceability, evidence
> admission and revalidation; it never replaces them and is never a universal
> mandate for ordinary software changes. No new lifecycle gate, claim database,
> parallel evidence bundle or dedicated programming language is introduced. No
> provider-specific syntax appears in the core. Reference semantics live in
> `contracts/semantics.py`; the payload schema is
> [`schemas/FORMAL_PROOF_EVIDENCE.schema.json`](../../schemas/FORMAL_PROOF_EVIDENCE.schema.json).

## 1. When formal proof applies

Formalize only a property whose importance and cost justify proof: permission
checks, state-machine safety, arithmetic or serialization invariants, memory
bounds, protocol and interface contracts. Physical HIL, EMC, intended-use and
operational behavior remain separately evidenced.

Approved domain policy selects claims, permitted tools and acceptable trust
levels. Do not force proof on `L0`/`L1` or on every `L3`/`L4` requirement.
Rattle is an experimental research preview (x86-64 Linux scope, trusted
source-to-MIR translation, known checker/frontend holes). It may run only in an
isolated research environment with curated trusted inputs and no credentials,
and **never** as a production eligibility source. Its profile is
`experimental` and is therefore not resolved for current admission.

## 2. Protecting the statement and assumptions (F1)

The statement, permitted input domain, specification dependency digests, proof
scope and accepted assumptions are frozen before implementation, using the
existing requirement record and typed baseline identity, not a replacement
requirements schema:

- `requirement-architect` and `test-designer` formulate proof obligations;
  `logic-gatekeeper` independently checks coverage, domain assumptions and
  non-vacuity before Gate 1 approval (or through an explicit scoped baseline
  change).
- A claim that is the subject of a formal obligation MAY carry an optional
  `formal_obligation` object (`obligation_ref`, `required_subject_scopes`). A
  requirement record in `REQUIREMENTS.v2` MAY carry optional
  `profile_specific` metadata (for example a linked formal specification or
  obligation reference); this is additive optional profile data, not a
  replacement requirements schema. Both are routing metadata, not authority;
  the accepted obligation record is maintained by the trusted provider outside
  candidate write authority.
- A stronger `requires`, weaker `ensures`, changed model or new axiom is a
  proposal or change request, never a repair to obtain a green verdict.
- At `L2`+ the applicable independence class applies; a fresh session or a
  different model alone does not authenticate independence
  ([Independence Classes](08_INDEPENDENCE_CLASSES.md)).

## 3. Proof evidence payload (F2)

One optional, versioned payload is carried in an evidence item's
`formal_proof` field inside the existing `EVIDENCE_BUNDLE.v2` extension
points. Fields:

| Field | Rule |
|---|---|
| `schema_version` | `"1.0"` |
| `obligation_ref` | `OBL-XXXX`; identifies the accepted obligation |
| `requirement_ref` | `REQ-XXXX@revision` |
| `theorem_ref` | Theorem or property identifier |
| `statement_digest`, `specification_digest` | SHA-256 digests of the frozen statement/specification |
| `subject_scope` | `model`, `source`, `ir`, `executable` or `bounded_transition_system` |
| `subject_digest`, `environment_digest` | Exact proof subject and environment digests |
| `verifier` | `tool_id`, `toolchain_digest`, `configuration_digest` |
| `verification_mode` | `checked_proof` (admitted), `bounded_checking`, `solver`, `unproved`, `dev` (rejected) |
| `verdict` | `verified` (admitted), `failed`, `incomplete`, `error`, `unknown` (rejected) |
| `assumptions` | Entries with `ref`, `digest`, `disposition_ref` |
| `axiom_inventory_digest` | Digest of the transitive axiom inventory |
| `dependency_manifest_digest` | Digest of imported definitions/build inputs |
| `proof_artifact_digest` | Digest of the immutable checker output |
| `raw_verdict_ref` | Immutable locator of the raw checker transcript |
| `limitations` | True, specific scope limits |

The payload is wrapped in the Evidence Bundle v2 item with existing claim IDs,
producer, `evidence_source` adapter/profile digest, `state_binding`,
`policy_binding`, `integrity` and `invalidation_dependencies`.
`integrity.digest` MUST equal the canonical-JSON SHA-256 of the `formal_proof`
payload (the reference serializer is
`json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`).

Initial reviewed profiles (registry catalog, status `candidate` / `candidate`
property profiles):

- `EAD-lean-formal-proof-v1` (`evidence_type: formal_proof`, `candidate`).
- `EAD-rattle-experimental-v1` (`evidence_type: formal_proof`, `experimental`;
  resolved only by historical snapshot lookup, never for current admission).
- `EVP-formal-property-L2`, `EVP-formal-property-L3`, `EVP-formal-property-L4`
  for `claim_type: formal_property`, requiring `state_binding`, `proof_checked`,
  `statement_bound`, `proof_scope_identified`, `assumption_inventory_present`
  and `toolchain_bound`.

### Controlled property vocabulary

| Property | Meaning |
|---|---|
| `proof_checked` | A checked proof (not a solver heuristic or unproved/dev mode) established the stated theorem |
| `statement_bound` | The checked theorem maps to the frozen obligation and requirement revision |
| `proof_scope_identified` | The claimed property matches the recorded subject scope |
| `assumption_inventory_present` | Required assumptions and axioms are recorded with dispositions |
| `toolchain_bound` | Exact tool, toolchain and configuration digests are bound |

A proof tool MUST NOT establish `specification_adequate`,
`assumptions_accepted`, `human_authority`, `organizational_independence`,
`intended_use_validation`/`intended_use_validated`, `physical_safety`,
`production_release_authorized`, `semantic_correctness`,
`executable_refinement`, `model_correctness`, `target_equivalence` or
`regulatory_compliance`. Claiming one is `EVIDENCE_PROPERTY_OVERCLAIM`. A
review or authority provider may establish its own explicitly scoped
properties. An evidence source's profile describes maximum capability, not a
self-issued assertion of trust.

## 4. Admission semantics (F3)

`evaluate_evidence_bundle(..., resolve_formal_obligation=...)`,
`evaluate_evidence_bundle_against_registry(..., resolve_formal_obligation=...)`
and `authorize_gate_transition(..., resolve_formal_obligation=...)` apply the
extension. `resolve_formal_obligation(obligation_ref)` returns the trusted,
independently accepted obligation record (or `None`; fail closed).

Accepted obligation record fields:

```yaml
obligation_ref: OBL-0042
claim_ref: CLM-FORMAL
requirement_ref: REQ-0042@2
theorem_ref: Authorization.no_revoked_access
subject_scope: model
allowed_subject_scopes: [model]
statement_digest: sha256:...
specification_digest: sha256:...
accepted_axiom_inventory_digest: sha256:...
permitted_tools:
  - tool_id: lean
    toolchain_digest: sha256:...
    configuration_digest: sha256:...
accepted_assumptions:
  - ref: ASSUMP-001
    digest: sha256:...
    disposition_ref: <trusted-review-ref>
required_obligations: [OBL-0042]
non_vacuity_review_ref: GATEKEEPER-REVIEW-17   # independent coverage/domain/non-vacuity review
dependency_manifest_digest: sha256:...   # or accepted_dependency_manifest_digests: [...]
subject_digest: sha256:...             # exact accepted proof subject
environment_digest: sha256:...         # exact accepted proof environment
accepted_proof_artifact_digest: sha256:...  # exact accepted checker output artifact
```

The evaluator recomputes payload integrity, compares every binding to the
resolved obligation and bundle, and rejects overclaims rather than silently
dropping unsupported properties. A checked proof is accepted only if the
statement/obligation mapping is independently accepted, the proof scope
matches the claim, tool/build provenance is permitted, assumptions and axioms
are accepted with durable dispositions, all required obligations are
discharged in the bundle, and the proof is current. A model proof does not
establish source/executable refinement; a proof for another claim is rejected
(`PROOF_SCOPE_MISMATCH`).

Stable reason codes:

| Code | Trigger |
|---|---|
| `PROOF_SCOPE_MISMATCH` | Subject scope not accepted for the claim, or evidence supports an unrelated claim |
| `PROOF_STALE` | Statement, specification, subject, environment, dependency manifest, requirement baseline or digest changed after acceptance |
| `PROOF_ASSUMPTION_UNAPPROVED` | An assumption is absent, digest-mismatched or lacks the accepted disposition; axiom inventory mismatch |
| `PROOF_STATEMENT_UNBOUND` | Obligation resolver absent/unresolved/malformed (including missing `non_vacuity_review_ref`), identity mismatch, or claim not bound |
| `PROOF_TOOL_UNTRUSTED` | Research-only tool, experimental profile, or tool/toolchain/configuration not permitted |
| `PROOF_OPEN_OBLIGATIONS` | A required obligation is missing or not discharged |
| `PROOF_INTEGRITY_MISMATCH` | `integrity.digest` does not match the canonical payload digest |
| `PROOF_MODE_UNSUPPORTED` | Verification mode is not `checked_proof` |
| `PROOF_VERDICT_NOT_VERIFIED` | Verdict is not `verified` or the result is not `pass` |

An unsupported mode, checker failure or open goal is never PASS. No solver
timeout is treated as success. Preserve contradictory failures: a later proof
does not erase adverse tests without a resolved finding (existing any-fail
rule). Unknown or missing dependencies require revalidation or rejection under
applicable policy.

## 5. AI influence and revalidation

Extend `agile-v-aibom` using its existing context and tool lineage: proof
generator identity, model/run ID when known, checker identity, package/skill
digests and exact observed inputs; never capture hidden reasoning or raw
secrets. Changing a proof model alone does not automatically invalidate
independently checked mathematical terms unless it changes a material
dependency or governing policy. Changing the checker, statement, assumptions,
imported definitions, build flags, target or relevant trust configuration
triggers impact assessment. Bind semantic changes to exact dependency coverage,
not global timestamps.

## 6. Runtime verification paths (F4 boundary)

The two initial runtime verification paths are deliberately **outside this
repository**; no checker adapter ships here and no invocation result is claimed:

| Path | Boundary | Status in this repository |
|---|---|---|
| Lean checked model proof | Runtime adapter under the existing integration/evidence boundary; small manually reviewed theorem with allowlisted dependencies, pinned toolchain, explicit axiom inventory, no `sorry`/admitted/custom unapproved axioms; fresh isolated check; captures exact statement, model/transcript and environment digests | Adapter **not implemented here**; the `EAD-lean-formal-proof-v1` profile describes maximum capability only. Gaining an adapter requires separate runtime work and genuine checker invocation. |
| Rattle experimental preview | Isolated x86-64 Linux research environment, curated trusted inputs only, no untrusted cache or credentials, verified build (never `.dev`/`--unproved`), complete build and executable digests, explicit trust-base record, newly generated verdict/axiom outputs; stale artifacts from a failed build never count | Adapter **unavailable/unimplemented here**; if it cannot be safely bootstrapped, ship only the documented unavailable adapter and never a synthetic passing result. Policy admission is refused regardless of a green research verdict. |

An adapter is an evidence producer, not an approval authority; it may not write
checker policy, trusted profiles or an independent result store. A solver
timeout, open goal, failed check, unsupported target or emulation result is
never PASS and emulation is never presented as target equivalence.

## 7. Formal models of the assurance kernel (F5 boundary)

The planned Lean model of the pure admission predicate and TLA+ model of
protected approval consumption (invariants `INV-1`..`INV-6`: trusted capable
source for every admitted claim; delegation never expands authority; untrusted
input cannot activate frozen policy or authority; single-use approval effect;
no wrong effect on subject/policy drift; unknown external result never triggers
a blind repeat) are **not yet checked or published**. No Lean or TLA+/TLC
toolchain is available in this repository's CI, so no model result, bound or
refinement claim is made. A model is not an implementation proof, and proving a
model does not make Python verified (`conformance/RUNTIME_STATUS.md`).

## 8. Implementation boundary and non-claims

The skills repository provides the payload schema, reviewed capability
profiles, reference admission semantics, negative fixtures and benchmark
cases. It does not ship a Lean or Rattle checker adapter, does not execute a
checker, and does not claim that any runtime implements this extension. No
claim is made that Python is verified. Checker adapters belong under a
runtime's existing integration/evidence boundary (optional extras, no
import-time dependency); they are evidence producers, not approval
authorities. A builder cannot write checker policy, trusted profiles or result
stores.
