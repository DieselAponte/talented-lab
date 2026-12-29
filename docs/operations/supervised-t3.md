# Operar Talented AI Stack desde T3 Code

Abre T3 con el proyecto donde vas a trabajar. En sus Settings → Providers verifica las instancias de Codex, OpenCode y Pi. Desde el terminal del worktree ejecuta el resolver del checkout canónico. Pega su salida en el hilo y el proveedor indicados con modo **Supervised**. Esa acción activa Talented AI Stack para la etapa. La política y las skills se referencian desde su fuente única. Las instrucciones propias de cada proyecto se cargan desde su worktree.

Copia `templates/project-workflow/routing.example.yml` fuera de los proyectos y registra los IDs autorizados para cada harness y perfil. Puedes listar varios modelos de Pi bajo el perfil adecuado. Si hay varios, elige uno al preparar la etapa con `--model ID`. Verifica que cada proveedor pueda recibir los datos de ese perfil.

## 1. Pide una implementación

En el proyecto de destino, añade `/.workflow/` a su `.gitignore` antes de abrir los worktrees. Crea `.workflow/runs/<TASK-ID>/` y copia el contenido de `templates/project-workflow/00-request.md` a `00-request.md` en el worktree de integración, creado desde `develop` o la base decidida por el equipo. Usa un ID compartido para el plan. Durante `bind-slice` el resolver crea los directorios de ejecución en los otros worktrees, junto con su solicitud, plan acotado, autorización y checklist.

> Tarea ADMIN-001. Quiero un panel administrador con un dashboard y el nuevo modelo `venta.entity.ts`. Divide frontend y backend donde las dependencias lo permitan. Propongo OpenCode en `feat/dashboard` y Pi en `feat/venta-model`. Define cómo coordinarán el contrato de datos y qué archivos y pruebas corresponden a cada rama. El dashboard debe mostrar los totales y sus estados vacío y de error. La entidad debe representar moneda y total de acuerdo con las convenciones del proyecto. Primero prepara el plan y señala qué decisiones requieren mi aprobación.

En los comandos, reemplaza las rutas simbólicas por las del host T3. Ejecuta `prepare --task ADMIN-001 --stage plan --routing "RUTA_ROUTING"` usando `python "RUTA_CANONICA/scripts/workflow.py"`. Abre la etapa de Codex y pega el mensaje preparado.

## 2. Reparte el plan y abre dos hilos

Codex determina qué trabajo es independiente y documenta `work_slices` en el frontmatter 1.1 del plan. Declara ramas distintas, archivos o directorios sin solapamiento, tareas y comandos reales. Para un directorio completo, termina el alcance con `/`. Si ambos frentes necesitan editar un archivo compartido o decidir un contrato, resuelve ese paso antes de abrir las dos ramas.

```yaml
work_slices:
  - id: dashboard
    harness: opencode
    branch: feat/dashboard
    paths: [apps/frontend/src/features/dashboard/]
    todo: [Construir el dashboard contra el contrato acordado]
    checks: [REEMPLAZAR_CON_EL_COMANDO_REAL_DEL_FRONTEND]
  - id: venta-model
    harness: pi
    branch: feat/venta-model
    paths: [apps/backend/src/ventas/]
    todo: [Implementar venta.entity.ts y sus pruebas]
    checks: [REEMPLAZAR_CON_EL_COMANDO_REAL_DEL_BACKEND]
```

1. Revisa el plan y registra Gate A desde el worktree de integración con `approve --task ADMIN-001 --gate A --confirm`.
2. En T3 abre dos worktrees desde el mismo commit aprobado, uno para cada rama. Registra cada uno con `bind-slice --task ADMIN-001 --slice dashboard --slice-project "RUTA_DASHBOARD"` y el equivalente para `venta-model`. Ejecuta estos dos comandos desde el worktree de integración.
3. El resolver genera para cada worktree una solicitud acotada, plan local, recibo y `TODO.md`. Desde cada worktree ejecuta `prepare --task ADMIN-001 --stage implement --claim --routing "RUTA_ROUTING"` e inicia el hilo correspondiente. Ambos pueden avanzar simultáneamente.
4. Cada agente aplica TDD en sus rutas, marca su checklist e informa comandos, resultados y commit probado en `03-Implementation-Report.md`. Incluye `checkout_head` en el frontmatter y el `plan_digest` del recibo local. El commit de cada slice requiere autorización según la política. Cuando el escritor se detenga, usa `release --task ADMIN-001 --stopped` en su worktree.

## 3. Releva un solo worktree si se agota una cuota

Si OpenCode se detiene, Pi puede retomar ese worktree después de detener y liberar al escritor anterior. El otro worktree conserva su propio progreso. Si Pi tampoco puede seguir, Codex usa un modelo GPT aprobado para terminar la implementación pendiente. Una tarea asignada originalmente a Pi también puede pasar a Codex.

Pide `HANDOFF.md` 1.1 con `from_harness`, tareas terminadas y pendientes, archivos cambiados y pruebas. Tras detener y liberar al escritor, ejecuta `snapshot --task ADMIN-001` en la rama afectada y copia su digest al handoff. Desde ese mismo worktree, `prepare --task ADMIN-001 --stage resume --claim --routing "RUTA_ROUTING"` verifica la autorización y los cambios y selecciona al siguiente harness. Mantén un solo escritor por worktree.

## 4. Integra, revisa e itera

1. De regreso en el worktree de integración, ejecuta `check-integration --task ADMIN-001 --slice-project "RUTA_DASHBOARD" --slice-project "RUTA_VENTA"`. Este comando verifica commits, alcance, checklist y TDD de cada rama. `prepare --stage integrate` prepara la revisión de integración de Codex.
2. Revisa los commits exactos registrados y autoriza el merge. Integra ambas ramas en el worktree de integración, ejecuta los tests del conjunto y registra el resultado con `checkout_head` igual al commit integrado. Todavía queda por revisar antes de publicar en `develop`.
3. Inicia `review` con Pi en un hilo de solo lectura. Puede elegir un modelo de su lista aprobada. Traspasa a Codex los hallazgos, la evidencia y las pruebas del build integrado. Usa Playwright cuando haya una UI en alcance.
4. Inicia `triage` con Codex. Pide defectos reproducibles, recomendaciones y dudas o decisiones de refactorización. Codex prepara el resumen y un prompt de corrección para el alcance confirmado. Si apruebas correcciones, registra Gate B con `approve --gate B --confirm` y usa `prepare --stage fix --claim` con el harness autorizado. Libera el escritor y repite las pruebas y revisión afectadas.
5. Prepara `closeout`. Revisa el resultado y autoriza el avance a `develop` y la publicación cuando corresponda a ese proyecto.

### Mensaje para el triage

> Codex, contrasta el informe de Pi con el plan, las pruebas y el diff integrado. Separa defectos reproducibles, mejoras e inconclusos. Dame el resumen, las dudas que debo decidir y el prompt para corregir únicamente los defectos que apruebe.

## Artefactos locales y documentación duradera

Cada worktree tiene su propio `.workflow/runs/<TASK-ID>/`. Dos ramas pueden usar el
mismo ID y el mismo nombre `TODO.md` sin escribir sobre el mismo archivo. El autor de
cada frente actualiza su checklist e informe. Para integrar, `check-integration` lee
los dos directorios locales, contrasta el plan y las pruebas y registra los commits
que se revisaron. Para un relevo, el siguiente harness abre el mismo worktree y
compara `HANDOFF.md` con el checkout y la aprobación. La coordinación usa esos
artefactos y las transiciones que supervisas en T3.

Ignora `/.workflow/` en el proyecto y en sus ramas antes de generar las corridas.
Conserva la carpeta local hasta cerrar la tarea. Si mueves la tarea a otro equipo,
transfiere el estado por un canal autorizado y vuelve a verificar rutas, rama, commit
y cambios locales. Un merge o push no mueve esos archivos temporales.

Lleva a `docs/` únicamente lo que se deba mantener con el código, como contratos,
decisiones de arquitectura, instrucciones de operación y resúmenes aptos para
compartir. Los commits incluyen también el código y las pruebas del proyecto.

### HANDOFF de demostración

Para publicar una demo, genera la evidencia con un repositorio y datos sintéticos.
Muestra la rama, el objetivo, qué terminó, qué quedó pendiente, las pruebas y la
siguiente acción. Sustituye nombres internos, rutas personales, URLs privadas y
salidas con datos reales. Excluye tokens, cookies y contenido de `.env`.
Acompaña las capturas o el `HANDOFF.md` publicado con una indicación de que son
ejemplos. Usa otro archivo local, con los datos verificables de esa ejecución, para
un relevo real.

## Flujo


```mermaid
flowchart TD
    A["Solicitud en T3"] --> B["Codex divide el plan y define los contratos"]
    B --> C{"Gate A"}
    C -->|Ajustes| B
    C -->|Aprobado| D["OpenCode · feat/dashboard · TODO y TDD"]
    C -->|Aprobado| E["Pi · feat/venta-model · TODO y TDD"]
    D -->|Cuota agotada| P["Pi retoma dashboard tras el handoff"]
    P -->|Pi no puede continuar| G["Codex GPT retoma el worktree afectado"]
    E -->|Pi no puede continuar| G
    D --> I["Ambas ramas listas con pruebas"]
    E --> I
    P --> I
    G --> I
    I --> J["Merge autorizado y pruebas del conjunto"]
    J --> K["Pi ejecuta Live Review"]
    K --> L["Codex verifica hallazgos y prepara el prompt"]
    L --> M{"¿Apruebas correcciones?"}
    M -->|Gate B| N["Ejecutar correcciones y volver a probar"]
    N --> K
    M -->|Resultado aceptado| O["Cierre y publicación autorizada en develop"]
```
