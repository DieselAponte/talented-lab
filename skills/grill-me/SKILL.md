---
name: grill-me
description: Interview the developer to resolve material decisions before planning. Use when acceptance criteria are missing, several designs are viable, data or contracts change, trade-offs exist, or the user asks to be grilled or for recommendations.
---

# Grill Me

## Before asking
Read the repository and the conversation. Never ask what they already answer.
Map unresolved decisions and identify which choices constrain the others. Resolve the upstream
decision first. Search the repository, requirements and existing decisions for evidence before
asking. When the evidence settles a choice, record it in the plan and proceed to the next dependency.
For a talented-lab intake, put open decisions in the draft plan after audit and link the draft in the planning brief. Use this questioning format for the next material decision when it needs a separate turn.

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

Ask about one material decision, give your recommended answer, and wait. When the developer
answers, record the choice and its implications. Recheck downstream questions and drop any the
answer already resolved.

## Rules
- Both options must be viable. Never add a weak option to favor the other.
- State costs of the recommended option as plainly as those of the alternative.
- If only one path is viable, say so and why instead of inventing a second.
- Accept a third answer or a hybrid, and point out its consequences.
- If an answer contradicts an earlier one or the code, raise it next.

## Finish
Stop when no remaining decision affects scope, behavior, contracts, risk or verification, or when the
developer says to stop. Keep reversible local choices as explicit assumptions if appropriate.
Summarize the resolved choices, assumptions and remaining blockers in the plan.
In `full` tasks, write `02-Implementation-Plan.md` with everything Gate A requires (`QUALITY-GATES.md`).

Output format: `agent-workflow/presets/02-grill-me.md`, `agent-workflow/presets/03-implementation-plan.md`.

Interview method informed by [Matt Pocock's grilling skill](https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md).
