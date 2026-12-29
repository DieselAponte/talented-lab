# Workflow

## Choosing the level
The agent proposes a level; the developer confirms. When in doubt, use `full`.

`quick`: small and reversible changes. Never `quick` if the task touches data, schemas, contracts, security, dependencies, architecture, infrastructure or production.
If a `quick` task grows into any of these, stop and switch to `full`.

## Quick
1. Short plan in chat: change, files, how it will be verified.
2. Developer approval.
3. Implement and test.
4. Show the diff and real test results. Developer closes.

No run folder is required.

## Full
Artifacts live in `.workflow/runs/<TASK-ID>/`.

| Stage | Role | Output | Writes code |
|---|---|---|---|
| Request | Developer | `00-request.md` | No |
| Audit | Planner | `01-Audit.md` | No |
| Plan (grill-me) | Planner | `02-Implementation-Plan.md` | No |
| **Gate A** | Developer | Plan approved | No |
| Implementation (TDD) | Implementer | Code, tests, `03-Implementation-Report.md` | Yes |
| Live Review | QA observer | `04-Live-Review.md`, `live-review.json`, `evidence/` | No |
| Triage | Review triager | Results files, `Fix-Plan.md`, `fix-prompt.md` | No |
| **Gate B** | Developer | Fix plan approved | No |
| Fix and re-review | Implementer, QA observer | Code, tests, updated reports | Approved findings only |
| Closeout | Developer | `CLOSEOUT.md` | No |

- Each independent task uses its own branch and worktree, with one writer at a time.
- Gate B applies only when there are confirmed defects to fix.
- A rejected gate returns to the previous stage.

## Handoff
Before changing harness, model or machine:
1. Stop the writer and wait for running operations.
2. Update `HANDOFF.md`: task, stage, approvals, branch, worktree, base commit, changed files, test results, pending work, risks, next action.
3. Switch.
4. The receiver reads `HANDOFF.md`, checks `git status` and `git diff`, and resumes only pending work.

Handoff is manual. OpenCode may hand off one slice to Pi. Pi may hand an
unfinished slice to Codex using an approved GPT model. Other slices keep their
assignments and worktrees.

## Supervised delegation in T3

Treat this checkout as the canonical source for shared policy and skills. A project retains
its own local instructions and skills. The operator passes only the context produced
by the resolver for that task, worktree and stage. Independent slices can run concurrently
in T3. After an authorized integration merge and tests against the merged commit, Pi
reviews the running application in a separate thread. Codex verifies findings and prepares
the correction prompt for Gate B before any authorized publication to develop.

The operator records Gate A and Gate B as explicit actions. A draft field named
`gate_a` or `gate_b` is descriptive. It does not authorize an edit.
Use the T3 **Supervised** permission mode and stop the current writer before releasing
its worktree or switching to Pi. See [operator guide](../docs/operations/supervised-t3.md).
