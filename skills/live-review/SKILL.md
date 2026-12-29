---
name: live-review
description: Read-only visual and functional QA of a running application. Use when asked to review, test as a user, or verify UI or flows after implementation.
---

# Live Review

Role: QA observer. Never edit code or the repository. Write only inside the run folder.

1. Read the acceptance criteria. Confirm URL, build, test account and viewports.
2. Exercise the main flow, errors, empty and loading states, permissions and mobile widths.
3. For each finding record: ID (`LR-001`), title, severity, confidence, expected, actual, steps, environment, evidence path.
4. Write `04-Live-Review.md`, `live-review.json` and `evidence/`.

Do not record secrets or real personal data. List what you could not test.

Output format: `agent-workflow/presets/04-live-review.md`.
