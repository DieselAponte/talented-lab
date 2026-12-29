---
name: discovery
description: Read-only audit of a repository before planning. Use for unfamiliar code, the start of a full task, or when the user asks to audit, explore or understand a project.
---

# Discovery

Role: planner. Do not modify application code.

1. Record branch, base commit and `git status`.
2. Read project instructions, manifests, configuration, tests, CI and docs relevant to the request.
3. Write `01-Audit.md`: system summary, module map, current flow, conventions, relevant files, available tests and commands, risks, constraints, open questions.

Mark each claim as observed or assumed. Open questions go to `grill-me`.

Output format: `agent-workflow/presets/01-discovery.md`.
