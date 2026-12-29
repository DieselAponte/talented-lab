---
name: grill-me
description: Interview the developer to resolve material decisions before planning. Use when acceptance criteria are missing, several designs are viable, data or contracts change, trade-offs exist, or the user asks to be grilled or for recommendations.
---

# Grill Me

## Before asking
Read the repository and the conversation. Never ask what they already answer.
List open decisions and order them by how much they change the plan.

## One question per turn
Use this format:

**Decision N: <question>**
Context: what you found and why it matters.

**Option A: <name>** (perspective it prioritizes, e.g. delivery speed)
- Pros:
- Cons:

**Option B: <name>** (a different valid perspective, e.g. maintainability)
- Pros:
- Cons:

**Recommendation:** A or B, why, and what would change your mind.

Then stop and wait.

## Rules
- Both options must be viable. Never add a weak option to favor the other.
- State costs of the recommended option as plainly as those of the alternative.
- If only one path is viable, say so and why instead of inventing a second.
- Accept a third answer or a hybrid, and point out its consequences.
- If an answer contradicts an earlier one or the code, raise it next.

## Finish
Stop when no remaining question would change the plan, or the developer says so.
Summarize: confirmed decisions, unconfirmed assumptions, pending decisions.
In `full` tasks, write `02-Implementation-Plan.md` with everything Gate A requires (`QUALITY-GATES.md`).

Output format: `agent-workflow/presets/02-grill-me.md`, `agent-workflow/presets/03-implementation-plan.md`.
