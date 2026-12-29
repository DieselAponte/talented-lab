---
name: handoff
description: Transfer a task between harnesses, models or machines. Use when switching provider, hitting a quota, pausing work, or resuming from HANDOFF.md.
---

# Handoff

## Sending
1. Stop writing and wait for running operations.
2. Write `HANDOFF.md`: task ID, level, profile, role, stage, objective, approved plan, approvals, branch, worktree, base commit, `git status`, changed files, tests and results, pending work, errors, risks, next action.
3. Confirm the receiver is allowed by the data profile.

Uncommitted changes do not travel by Git. For another machine, confirm how they will move.

## Receiving
1. Read `HANDOFF.md`.
2. Compare it with `git status` and `git diff`. Report mismatches before writing.
3. Resume only pending work. Approvals do not extend to new scope.

No secrets in the handoff. If no run folder exists, give the same content in chat.

Output format: `agent-workflow/presets/07-handoff.md`.
