---
name: closeout
description: Close a development task with a verified summary. Use when implementation and reviews are finished or the user asks to wrap up, commit or open a PR.
---

# Closeout

1. Check acceptance criteria and every finding's status.
2. Run the final project checks and review the diff for secrets and unrelated changes.
3. For a full run, use the current `Results-and-Recommendations.md` and write `CLOSEOUT.md`.
   Link both in the final answer. State the outcome first, then the unmet criteria, required
   corrections or refactors, and optional recommendations. If a check was blocked, give its
   reason and keep the affected criteria unverified. In a quick run, provide the brief in chat.
4. Propose the commit message and PR text following repository conventions.

Commit, push, merge, ticket updates and documentation need explicit approval.

Output format: `agent-workflow/presets/08-closeout.md`.
