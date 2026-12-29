---
name: tdd
description: Implement approved changes with test-driven development. Use for any feature, bug fix or refactor after plan approval.
---

# TDD

Role: implementer. Requires an approved plan (Gate A, Gate B for fixes, or quick approval).

For each behavior:
1. Red: write the test and confirm it fails for the expected reason.
2. Green: make the smallest change that passes.
3. Refactor: clean up with tests passing.

- For a refactor, first make sure tests cover current behavior.
- A bug fix starts with a test that reproduces it.
- Never weaken or delete a test to get a pass.
- If testing is not possible, say why and state the residual risk.
- If the plan is wrong or too narrow, stop and ask.

Report (`03-Implementation-Report.md` in `full`): files and intent, commands run with exit codes, results, skipped checks, risks, pending work.
Use YAML frontmatter with `schemas/implementation-report.schema.json`. Copy the plan digest from the Gate A receipt. Record actual exit codes and use a null exit code for skipped checks.
