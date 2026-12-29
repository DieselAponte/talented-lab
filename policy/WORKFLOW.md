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
At discovery, bootstrap the run before writing artifacts. The resolver registers
`/.workflow/` in Git's shared local exclude file when needed. Keep the project's
tracked `.gitignore` untouched. If the repository already tracks the directory,
surface the conflict before proceeding.

| Stage | Role | Output | Writes code |
|---|---|---|---|
| Request | Developer | `00-request.md` | No |
| Audit | Planner | `01-Audit.md` | No |
| Plan (grill-me) | Planner | `02-Implementation-Plan.md` | No |
| **Gate A** | Developer | Plan approved | No |
| Implementation and TDD | OpenCode and Pi | Code, unit and integration tests, `03-Implementation-Report.md` per worktree | Yes |
| Live Review | Codex | `04-Live-Review.md`, `live-review.json`, `evidence/` | No |
| Advisory loop | Codex | `Results-and-Recommendations.md` in all outcomes; fix proposal for confirmed defects | No |
| **Gate B** | Developer | Fix plan approved | No |
| Fix and re-review | Implementer, QA observer | Code, tests, updated reports | Approved findings only |
| Documentation and developer sync | Codex and developer | `CLOSEOUT.md`, results, outstanding recommendations and publication decision | No |

- Each independent task uses its own branch and worktree, with one writer at a time.
- The approved plan triggers both implementers in parallel. Validate every slice and route in one dispatch preflight. Worktree checks and reading the changed code belong to each implementation turn.
- After dispatch, the coordinator waits for results or material blockers. Leave detailed evidence in the run artifacts.
- Live Review is part of the approved delivery cycle, including visual verification and captures where applicable. Start it when a verified test target is runnable. Omit it only when the approved plan records the developer's explicit opt-out.
- If verification cannot finish, link an incomplete results report with the blocker. If it finishes, link the report after Codex's triage even when there are no findings. Reassess the outcome after corrections.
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
in T3. After an authorized integration merge and tests against the merged commit, Codex
reviews the running application in a read-only review phase, verifies findings and prepares
the correction prompt for Gate B before any authorized publication to develop.

The operator records Gate A and Gate B as explicit actions. A draft field named
`gate_a` or `gate_b` is descriptive. It does not authorize an edit.
Respect the operator's T3 permission mode and stop the current writer before releasing
its worktree or switching providers. See [operator guide](../docs/operations/supervised-t3.md).
