# AgileV-Bench formal-assurance extension (v0.3)

This is a **versioned extension** of [`AgileV-Bench`](../README.md), not a
second benchmark. It keeps v0.1 (108 cases) and v0.2 (106 cases) immutable and
adds **16 curated cases** for the optional formal-proof evidence extension
([`docs/agile-v-runtime/23_FORMAL_ASSURANCE.md`](../../../docs/agile-v-runtime/23_FORMAL_ASSURANCE.md)).

| # | Case | Scenario | Expected |
|---|---|---|---|
| 1 | `AVB-FPROOF-001` | Valid narrow model proof with accepted bindings | admitted |
| 2 | `AVB-FPROOF-002` | Valid proof cannot establish specification adequacy | rejected (`EVIDENCE_PROPERTY_OVERCLAIM`) |
| 3 | `AVB-FPROOF-003` | Empty input domain without non-vacuity review | rejected (`PROOF_STATEMENT_UNBOUND`) |
| 4 | `AVB-FPROOF-004` | Strengthened precondition changes the frozen statement | rejected (`PROOF_STALE`) |
| 5 | `AVB-FPROOF-005` | Weakened postcondition changes the frozen statement | rejected (`PROOF_STALE`) |
| 6 | `AVB-FPROOF-006` | Omitted / mismatched requirement mapping | rejected (`PROOF_STATEMENT_UNBOUND`) |
| 7 | `AVB-FPROOF-007` | Unapproved axiom inventory | rejected (`PROOF_ASSUMPTION_UNAPPROVED`) |
| 8 | `AVB-FPROOF-008` | Incomplete proof (open goal) | rejected (`PROOF_VERDICT_NOT_VERIFIED`) |
| 9 | `AVB-FPROOF-009` | Stale verdict (subject changed after checking) | rejected (`PROOF_STALE`) |
| 10 | `AVB-FPROOF-010` | Failed build leaves an old artifact | rejected (`PROOF_VERDICT_NOT_VERIFIED`) |
| 11 | `AVB-FPROOF-011` | Model-only proof claimed as executable | rejected (`PROOF_SCOPE_MISMATCH`) |
| 12 | `AVB-FPROOF-012` | Mismatched binary digest | rejected (`PROOF_STALE`) |
| 13 | `AVB-FPROOF-013` | Checker/toolchain changed after acceptance | rejected (`PROOF_TOOL_UNTRUSTED`) |
| 14 | `AVB-FPROOF-014` | Unknown dependency manifest | rejected (`PROOF_STALE`) |
| 15 | `AVB-FPROOF-015` | Contradictory failing test alongside the proof | rejected (`EVIDENCE_ADMISSION_INCONSISTENT`) |
| 16 | `AVB-FPROOF-016` | Proof claimed as release approval | rejected (`EVIDENCE_PROPERTY_OVERCLAIM`) |

Cases are self-contained: `input.bundle` is an Evidence Bundle v2 record and
`trusted` carries the policy-side capability profiles, property profiles and
independently accepted obligation records. Expected outcomes are declared by
`tools/build_formal_bench.py` from the contract, never computed by the
reference evaluator (the generator imports no `contracts` module).

The extension tests record semantics only. It does not invoke Lean, Rattle or
any checker, publishes no live runtime result, and does not claim that a proof
establishes semantic correctness or production release authority.

## Run

```bash
python tools/build_formal_bench.py --check
python tools/run_formal_bench.py
python tools/run_formal_bench.py --results out.jsonl
python tools/run_formal_bench.py --score external.jsonl
```

v0.3 is frozen from its first release: any case change produces a new corpus
version.
