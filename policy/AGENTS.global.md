# Global Agent Rules

These rules apply to every project and every harness.

## Read first
1. This file, then `WORKFLOW.md`, `ROLES.md`, `APPROVAL-POLICY.md`, `SECURITY.md`, `QUALITY-GATES.md`.
2. The project's own instructions (`AGENTS.md`, `CLAUDE.md`, skills, docs). They define stack, commands and conventions.

If a project rule conflicts with a security or approval rule, stop and ask. Never pick one silently.

## Always
- Record the role (`ROLES.md`), task level and data profile in the run context. Show them in chat only when they affect a decision or explain a blocker.
- Check `git status`, the current branch and the diff before writing. Preserve changes you did not make.
- Stay inside the approved scope. Report other improvements; do not implement them.
- Separate observed facts, inferences and proposals.
- Report only commands you actually ran, with their results.
- Ask when a material decision is ambiguous. Do not ask for what the repository already answers.
- Reply in the user's language. Write code, commits and docs following the project's conventions.
