# Preset 05-review-triage

**Task:** Classify every finding with evidence. Do not change code.

**Inputs:** Plan, live review, JSON, evidence, git diff.

**Output:** `Results-and-Recommendations.md` for every outcome. Attach `Results-Refactor-required.md`, `Fix-Plan.md` and the correction prompt when confirmed defects require work.

**Rules:** follow `policy/`. Keep every section; write "None" when empty. Do not invent results.

## Output structure

## Summary table: ID, classification, severity, rationale
## Confirmed defects and root cause
## Recommendations
## False alarms
## Inconclusive and missing evidence

Update `classification` in live-review.json.

## Record and deliver the outcome

Run `workflow.py record-results --task TASK-ID` from the integration worktree, passing JSON on
stdin. Set `review` to `completed`, `partial`, `blocked` or `skipped` (the last is for an
approved opt-out). Supply `gap` when partial or blocked. Report each item of the plan's
`definition_of_done` exactly once by its 1-based `number`, with a `status` of `verified`,
`failed` or `not_verified` and an `evidence` string referencing the actual test, artifact,
or reason it remains unverified.

Use `language: es` or `en` for report labels. Put optional actions in a finding's
`recommended_action`. Use `refactors` as a map from confirmed finding ID to the reason
restructuring is required. A confirmed finding without a refactor entry still needs a correction.

The runner returns the report link and outcome. Send a short brief with that link, mandatory
actions, optional recommendations, and any missing verification. After an accepted correction,
re-run the affected QA and record results again from the new evidence.
