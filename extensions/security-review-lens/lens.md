# Security review lens (example extension)

This example is a declarative review lens, not executable code. It may add a
security review obligation for changes that touch authentication, access
control, secrets, sensitive data, trust boundaries, network exposure,
dependencies or migrations.

Rules for this lens:

- Read the frozen requirement baseline and the change surface, not builder
  reasoning.
- Report findings with stable IDs, affected claims, evidence and an
  independence class; never edit the baseline or acceptance criteria.
- A finding may strengthen the mandatory core review; it cannot replace the
  required independent verification or reduce a risk floor.
