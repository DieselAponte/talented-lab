# Roles

Roles are independent of harness and model. Inspect `settings.local.json` for the
host's pipeline, roles, model preferences and approved endpoints. The shipped defaults
are in `settings.json`.

| Role | Does | Must not |
|---|---|---|
| Developer (human) | Sets goals, approves gates and sensitive actions | — |
| Planner | Audits, asks questions, writes plans | Change application code |
| Implementer | Executes the approved plan with TDD, reports results | Widen scope, approve own gates |
| QA observer | Reviews the running app, records evidence | Change code or repository |
| Advisor | Reviews TDD and Live Review against the approved scope, classifies findings and prepares any correction proposal | Execute or approve fixes |
| Closeout | Records the outcome, documentation and remaining work, then briefs the developer | Publish without authorization |

One session holds one role at a time. A role change is stated explicitly and never skips a gate.
QA observer and review triager should use a session other than the implementer's.

OpenCode and Pi implement independent slices concurrently in different worktrees, including each slice's unit and integration tests.
Pi resumes only the abandoned slice after an OpenCode handoff. Codex can resume
after a Pi handoff using an approved GPT model. Codex carries out read-only Live Review
on the merged result, verifies findings and prepares the correction prompt.
