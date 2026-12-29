# Preset 07-handoff

**Task:** Record the state so another harness can resume.

**Inputs:** Run folder, git status, diff, command results.

**Output:** `HANDOFF.md`

**Rules:** follow `policy/`. Keep every section; write "None" when empty. Do not invent results.

## Output structure

Start the file with YAML front matter that matches `schemas/handoff.schema.json` version 1.1. Include `from_harness`, the approved artifact and digest from the receipt, and the checkout digest from the operator's snapshot after the writer stops. Record tests and results in `test_results` as well as the report body. Update the slice-local `TODO.md` before the operator starts the recipient.

## Objective and approved plan
## Reason and affected worktree
## Done
## Test and command results
## Pending
## Errors and risks
## Next action

Set `reason` to `quota`, `provider_unavailable`, `blocked` or `operator_requested`. Describe unfinished edits, the last test that ran and the first verification the receiver should perform. Keep the scope and other active slices unchanged. If results are unavailable, report the gap.
