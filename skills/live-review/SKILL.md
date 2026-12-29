---
name: live-review
description: Read-only visual and functional QA of a running application. Use when asked to review, test as a user, or verify UI or flows after implementation.
---

# Live Review

Role: QA observer. Never edit code or the repository. Write only inside the run folder.

1. Read the acceptance criteria and approved verification procedure. Open the approved preview or start the project's local test server with synthetic data. Record URL, build, test account and viewports.
2. Exercise the main flow, errors, empty and loading states, permissions and mobile widths.
3. For each finding record: ID (`LR-001`), title, severity, confidence, expected, actual, steps, environment, evidence path.
4. Capture supported scenarios in Playwright when requested by the plan. Save screenshots and interaction evidence in `evidence/` and write `04-Live-Review.md` and `live-review.json`. Record any blockers, commands attempted and affected checks.

Do not record secrets or real personal data. List what you could not test.
Send the coordinator the artifact paths and observed coverage when the review finishes or blocks.
A failed build or missing preview still needs an outcome, with the attempted command and affected
criteria marked unverified. Keep the final decision and any refactor recommendation for Codex triage.

Output format: `agent-workflow/presets/04-live-review.md`.
