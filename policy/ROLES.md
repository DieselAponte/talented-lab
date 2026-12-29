# Roles

Roles are independent of harness and model. The mapping lives only in `models/model-routing.yml`.

| Role | Does | Must not |
|---|---|---|
| Developer (human) | Sets goals, approves gates and sensitive actions | — |
| Planner | Audits, asks questions, writes plans | Change application code |
| Implementer | Executes the approved plan with TDD, reports results | Widen scope, approve own gates |
| QA observer | Reviews the running app, records evidence | Change code or repository |
| Review triager | Classifies findings, writes fix plan and prompt | Execute fixes |

One session holds one role at a time. A role change is stated explicitly and never skips a gate.
QA observer and review triager should use a session other than the implementer's.

OpenCode and Pi may implement independent slices concurrently in different worktrees.
Pi resumes only the abandoned slice after an OpenCode handoff. Codex can resume
after a Pi handoff using an approved GPT model. Pi runs Live Review on the merged
result. Codex verifies the findings and prepares the correction prompt.
