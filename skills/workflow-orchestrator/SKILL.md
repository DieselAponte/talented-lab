---
name: workflow-orchestrator
description: Entry point for any development task. Use when the user asks to build, fix, refactor, audit or continue work in a repository, even without mentioning the workflow.
---

# Workflow Orchestrator

Read the canonical `policy/WORKFLOW.md` for stages and gates.

1. Read the project instructions and enforce the run's data profile. Use `work` when it is absent.
2. Reuse the intake record in T3. Outside that entry point, choose `quick` or `full` under the workflow policy and generate the task ID if needed.
3. Guide T3 planning with the implementation-plan preset. Keep run metadata internal and present the brief with only decisions that need the developer.
4. After approval, dispatch directly to implementation and TDD. Resume a stopped slice only with its verified handoff. Continue directly to Live Review when verification can run. After triage, Gate B applies only to confirmed defects.

Never cross a gate without the developer's explicit approval.

`00-request.md` starts with front matter matching `agent-workflow/schemas/task.schema.json`.
