---
name: workflow-orchestrator
description: Entry point for any development task. Use when the user asks to build, fix, refactor, audit or continue work in a repository, even without mentioning the workflow.
---

# Workflow Orchestrator

Rules live in `agent-workflow/policy/`. Read `WORKFLOW.md` for stages and gates.

1. Read the project instructions and `data_profile` (missing means `work`). Apply `SECURITY.md`.
2. Look for `.workflow/runs/<TASK-ID>/`. Resume only when the operator launches the resume stage and supplies the verified handoff.
3. Propose `quick` or `full` with one reason. Wait for confirmation.
4. `full`: ask for the task ID if none exists, then create the run folder and `00-request.md` (objective, context, constraints, acceptance criteria, profile).
5. Announce the current role and stage. In T3 load the shared and local skills listed in the operator's prepared stage. After triage, Gate B applies only to confirmed defects. Otherwise proceed to closeout when the developer starts it.

Never cross a gate without the developer's explicit approval.

`00-request.md` starts with front matter matching `agent-workflow/schemas/task.schema.json`.
