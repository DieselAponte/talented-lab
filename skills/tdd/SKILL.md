---
name: tdd
description: Implement approved changes with test-driven development. Use for any feature, bug fix or refactor after plan approval.
---

# TDD

Role: implementer. Requires an approved plan (Gate A, Gate B for fixes, or quick approval).
Use the bound slice paths, approved behavior and existing repository commands. Read local
instructions for the files you touch. Load additional skill references only when the task needs them.
Update `TODO.md` after each milestone. Record observed test results, the next action and blockers.
After compaction reload the slice plan and checklist. Send one report per worktree to Codex with
unit and integration outcomes, failures and proposed refactors.

For each behavior:
1. Red: write the test and confirm it fails for the expected reason.
2. Green: make the smallest change that passes.
3. Refactor: clean up with tests passing.

- For a feature, use the approved behavior and shared contracts to write the smallest failing acceptance check for the slice.
- For a refactor, capture current behavior with characterization tests before restructuring.
- For a bug fix, use the verified reproduction as the first failing test and report what changes after the fix.
- For visual or asset work, prefer a reproducible artifact check when possible. Examples include a Playwright assertion against the project's test server or a scene export check against an approved polygon budget. Record the command, fixture, build or asset version and result.
- Never weaken or delete a test to get a pass.
- If testing is not possible, say why and state the residual risk.
- If the plan is wrong or too narrow, stop and ask.

Report (`03-Implementation-Report.md` in `full`): files and intent, commands run with exit codes, results, skipped checks, risks, pending work.
Use YAML frontmatter with `schemas/implementation-report.schema.json`. Copy the plan digest from the Gate A receipt. Record actual exit codes and use a null exit code for skipped checks.
