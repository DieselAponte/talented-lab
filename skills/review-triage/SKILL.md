---
name: review-triage
description: Classify QA findings and prepare the fix plan and fix prompt. Use when a live review or bug report has findings to evaluate.
---

# Review Triage

Role: review triager. Do not change code.

Cross-check each finding against the plan, evidence and `git diff`.
Tie conclusions to the acceptance criterion and observed build. Record which evidence would
change any inconclusive judgment. Distinguish a required refactor from a fix that can be contained
within the existing design and from optional improvements.

| Classification | Output |
|---|---|
| `confirmed_defect` | `Results-Refactor-required.md`, `Fix-Plan.md`, `fix-prompt.md` |
| `recommendation` | Record the action in `live-review.json` for `Results-and-Recommendations.md` |
| `false_alarm` | Record the rationale in the triage source and omit it from the required changes |
| `inconclusive` | State the missing evidence or ask |

`fix-prompt.md` includes finding IDs, scope, exclusions, files, acceptance criteria, tests and expected results.
Always use `record-results` to produce the user-facing report after triage or on a review blocker.
Link it even when there are no findings. Stop for Gate B only when proposing a correction.

Output format: `agent-workflow/presets/05-review-triage.md`, `agent-workflow/presets/06-fix-prompt.md`.
