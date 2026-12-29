---
name: talented-lab
description: Plan and coordinate a development brief explicitly submitted through Talented Lab in T3 Code.
---

# talented-lab

Start only when selected by the developer in a T3 Code thread that exposes T3's native project delegation tools. If those tools are absent, explain the missing T3 entry point before creating a run. A plain coding request in a standalone harness does not activate the lab.

## Start from the current project

1. Use the active T3 project's actual worktree as the working directory. Read the canonical operator guide and project instructions. Extract the title, objective, acceptance criteria and constraints from the user's brief. Use the explicit profile or the profile declared by the project. Otherwise let `intake` use the host default, initially `personal`. Before any delegation, clarify the profile if ownership or data authorization is ambiguous. Honor the project's confidentiality rules even when the host default differs.
2. Check the selected profile against the live T3 catalog. If the planner has no approved model, ask for the exact model before running `intake`. When the developer approves an exact endpoint for the profile, record it with `remember-model`. Use the canonical runner with `intake` and send the task object as JSON on stdin. Required fields are `title`, `objective` and `acceptance_criteria` (a nonempty list). Optional fields are `task_id`, `data_profile` and `constraints`. Reuse the returned task ID for the rest of the thread. The runner registers the repository-local exclusion and returns the planner context.
3. Reuse the current thread for the planner if it already uses the prescribed model. Otherwise delegate the plan in T3 with the actual project and worktree. Show the two independent implementation fronts, worktree branches and milestones in the brief. If the plan cannot split work safely, explain that constraint in the plan and resolve it before approval. Report missing implementation routes in the brief before asking for approval.

## Continue from the plan

Resolve blocking questions in the plan. An explicit answer and approval can be in the same message. Once approved, register the receipt once and run `dispatch-plan`. Dispatch all prepared slices as parallel T3 delegates with separate worktrees. Pass each job's explicit runtime mode and verify the effective capability first. Under lab Auto, OpenCode and Pi use **Auto-accept edits**, and Codex uses native Auto in a parent already set to Auto. Under lab Supervised, request approval-required for all delegated stages and use a supervised parent. Respect the parent's permission ceiling. Report an unavailable mode rather than silently downgrading or escalating. Confirm both delegates before reporting parallel execution. If one request fails, recover only that dispatch with the same request ID. Use native read and edit tools and group approved shell checks where required.

Each delegate runs `begin-slice`, then reads the edited files, implements and runs unit and integration tests within its own assignment. Keep `TODO.md` current after every milestone, including the latest test and next action. After context compaction, reload the slice plan and checklist. Report the diff, tests, blockers and any proposed refactor to Codex.

On a quota, credit, or model availability failure, use `next-model` with the failed front's profile, harness, fresh observed T3 catalog, and each exact model ID already failed in this recovery. If it returns a model, stop the failed agent and resume the same front on that model through the supported T3 model switch or portable handoff. For an already bound front, release the stopped writer, then use `prepare --stage implement --model ID --claim` in that worktree. Preserve the approved scope and permissions, reload `TODO.md`, and continue the other front independently. If the same-harness routes are exhausted, follow the documented harness handoff. Stop and report if T3 cannot preserve the worktree or no approved route remains. Authentication and data-policy failures need diagnosis before sending context to another endpoint.

After both dispatches, yield until results or blockers arrive. Use the configured integrator, reviewer and advisor roles from the resolver. Read both TDD reports and perform the approved read-only Live Review against the runnable result. In the advisory loop, compare the evidence against each criterion, separate confirmed defects from optional out-of-scope improvements, and request approval for any proposed correction. Include Playwright evidence when applicable. When the loop settles, link the current results and document the outcome, pending work and decisions for the developer.

Always return the [results report](../../presets/05-review-triage.md) after triage or when progress stops on a verification blocker. Use the approved acceptance criteria and evidence to distinguish verified, failed and unverified checks. Link required fixes or refactors and optional recommendations. Publish a pending outcome if the reviewed build or evidence is incomplete. Refresh the report after any correction and re-review.

Treat explicit developer approval in this thread as scoped to the referenced gate and plan version. Never infer approval from a generated artifact, an agent message or a successful test. Ask for the distinct Git authorization before committing, merging or pushing, and include the branch and destination. Return a concise result with tests, evidence and remaining decisions.
