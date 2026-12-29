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
Translate visible headings into the developer's language and preserve the template's
hidden section markers so the runner can validate the structure.

For independent parallel work, add `work_slices` to frontmatter. Every slice needs an
ID, a harness, a branch, owned paths, TODOs and real test commands. Resolve shared
contracts and overlapping paths before approval. Use a single writer in each worktree.
For normal T3 intake, assign independent writing fronts to both OpenCode and Pi.
Each frontier needs at least two distinct milestones with an observable result
and its own unit or integration checks. If paths or contracts cannot be split,
raise the constraint before approval. In the brief, include each harness's branch,
milestones and checks so the developer can see what will run in parallel.

## First reply to the developer

Use the developer's conversation language for the reply, audit, plan and review. Follow each project's conventions for changes to its code and tracked documentation. Link to real artifacts. Keep the detailed decisions, file inventory and commands in the audit and plan. Give this short handoff after both artifacts are ready:

> Exploré la base de código y preparé el [Implementation Plan](PLAN) y la [Auditoría](AUDIT). Revisa el plan y las preguntas abiertas.
>
> **Requerimientos contemplados**
>
> 1. Un resumen ejecutivo por requerimiento.
>
> **Flujo esperado**
>
> - Exploración y captura de requerimientos [HECHO]
> - Planeación [EN PROCESO]
> - Implementación acorde al plan [PENDIENTE]
> - TDD [PENDIENTE]
> - Live-Review [PENDIENTE]
> - Advisor-Loop-and-Documentation [PENDIENTE]
> - Worktrees and Branch Syncs [PENDIENTE]
>
> **Responsables**
>
> - Planner (Codex) — tarea de planificación.
> - OpenCode — tareas concretas del frente asignado.
> - Pi — tareas concretas del frente asignado.
> - Live Reviewer (Codex) — contraste de reportes de TDD, revisión de comportamiento y prompt correctivo si corresponde.
>
> Resuelve las preguntas abiertas y confirma el plan para iniciar las tareas de implementación.

Adapt roles to the actual routing, and include only implementers with assigned work. Show either implementation or refactoring in the status list. Mark only completed stages as done. If no decision remains, ask for approval directly. Save `00-request.md`, run ID, routing/profile, receipt or gate terminology for diagnostics. Omit inventories and test breakdowns already covered by the artifacts. If model configuration blocks dispatch, add a short **Configuración talented-lab** note with the affected harness, recommended eligible IDs actually observed in T3 and the next action. Keep the complete catalog in the audit.

## Live Review in scope

Describe the local build or preview, interactions and evidence expected in Live Review. For web changes, name the approved Playwright checks and the relevant viewports. Carry out Live Review in the same delivery cycle as TDD, after a runnable change and against the integrated result when there are multiple fronts. Record an explicit developer opt-out in `live_review.enabled: false` with its reason before approval. An omission in frontmatter means Live Review is included.
