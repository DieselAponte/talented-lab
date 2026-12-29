# Preset 03-implementation-plan

**Task:** Write the plan for Gate A. Do not implement.

**Inputs:** Request, audit, decisions.

**Output:** `02-Implementation-Plan.md`

**Rules:** follow `policy/`. Keep every section; write "None" when empty. Do not invent results.

## Output structure

Use [the plan template](../templates/project-workflow/02-Implementation-Plan.md).
The heading structure and frontmatter use schema version 1.1. Record questions that
prevent implementation in `blocking_questions`. Human approval is recorded separately
from this Markdown document.

For independent parallel work, add `work_slices` to frontmatter. Every slice needs an
ID, a harness, a branch, owned paths, TODOs and real test commands. Resolve shared
contracts and overlapping paths before approval. Use a single writer in each worktree.
