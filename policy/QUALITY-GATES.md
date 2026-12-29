# Quality Gates

## Gate A: plan
Objective, scope and exclusions, files, decisions, sequence, test strategy, risks, rollback, validation commands, definition of done. No open blocking question.

## Implementation done
- For new behavior: test fails for the expected reason, then passes, then refactor.
- Project tests, lint, typecheck and build run, or each skipped one is explained with its residual risk.
- Diff contains only approved changes and no secrets.

## Findings
Each has a stable ID, classification (`confirmed_defect`, `recommendation`, `false_alarm`, `inconclusive`), severity, expected, actual, reproduction steps, environment and evidence.

## Gate B: fix plan
Only `confirmed_defect` findings, each mapped to scope and tests.

## Closeout
Acceptance criteria met or explicitly deferred, final diff reviewed by the developer, CI result recorded when CI exists.
