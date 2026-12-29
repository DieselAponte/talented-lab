# Operar talented-lab desde T3 Code

## Entrada mediante la skill

En el host, registra la skill una vez con el [asistente de instalación](../../README.md#instalación-en-el-host-de-t3). Abre un hilo Codex en el proyecto de T3. Escribe `/talented-lab`, selecciona la skill y añade el contexto de trabajo. Si el menú de slash está configurado para ocultar skills, usa `$talented-lab`. El primer turno usa el worktree actual y prepara la auditoría y el plan. El agente coordina los cambios de etapa y tú apruebas el plan y las correcciones cuando corresponda. El registro añade un lanzador explícito al catálogo de Codex. Su procedimiento requiere las herramientas nativas de T3 para iniciar el flujo.

Los comandos de abajo también sirven para diagnosticar precondiciones del resolver sin lanzar proveedores.

Abre T3 con el proyecto donde vas a trabajar. En Settings → Providers verifica Codex, OpenCode y Pi. La política y las skills se referencian desde su fuente única. Cada proyecto conserva sus instrucciones locales.

## Configuración del host

`settings.json` contiene los valores iniciales. Ejecuta `workflow.py migrate-settings --apply`
una sola vez para obtener `settings.local.json` con el pipeline, roles, preferencias y autorizaciones anteriores.
En ese archivo, `roles` asigna el harness, `models` fija el modelo preferido y
`profiles.<perfil>.<harness>` enumera los modelos autorizados. Puedes agregar perfiles y
seleccionar uno en tu solicitud. Sin una elección explícita o declarada por el proyecto,
se usa `default_profile`, inicialmente `personal`. Los perfiles adicionales usan las
restricciones de trabajo salvo que hayas definido qué datos pueden enviar. Si hay varios modelos elegibles, `defaults.<perfil>.<harness>` elige el preferido
dentro del perfil. `show-settings` muestra la configuración efectiva.

`configuration --profile personal --visible-catalog RUTA` compara los IDs autorizados
con los observados en T3.

Tras la primera autorización del ID exacto observado para su perfil, el coordinador usa
`remember-model --profile PERFIL --harness HARNESS --model ID --visible-catalog RUTA --confirm`.
La preferencia se guarda para otras tareas de ese perfil en `settings.local.json`,
fuera de Git. La autorización personal y la laboral se registran por separado.

## 1. Pide una implementación

Invoca `/talented-lab` en el hilo del proyecto y escribe tu prompt. El orquestador usa el worktree activo, crea la solicitud y excluye los artefactos temporales mediante las exclusiones locales de Git. Si `.workflow/` ya está versionada, señala el conflicto. La [plantilla de solicitud](../../templates/project-workflow/00-request.md) documenta el formato interno.

## 2. Reparte el plan y abre dos hilos

Codex determina qué trabajo es independiente y documenta `work_slices` en el frontmatter 1.1 del plan. Declara ramas distintas, archivos o directorios sin solapamiento, tareas y comandos reales. Para un directorio completo, termina el alcance con `/`. Si ambos frentes necesitan editar un archivo compartido o decidir un contrato, resuelve ese paso antes de abrir las dos ramas.

1. Revisa el plan y registra la aprobación de implementación desde el worktree de integración con `approve --task ID-TAREA --gate A --confirm`.
2. El coordinador ejecuta `dispatch-plan` para comprobar ambos frentes y modelos antes de enviarlos. Pide a T3 un worktree aislado por frente desde el commit aprobado y despacha los dos harnesses asignados en paralelo. Dentro de cada hilo, `begin-slice --task ID-TAREA --slice FRENTE --integration-project "RUTA_INTEGRACION"` para cada frente verifica la base, vincula la rama aprobada y reclama el escritor.
3. Cada agente implementa y ejecuta pruebas unitarias y de integración en el mismo encargo. Actualiza `TODO.md` tras cada hito con la última prueba y la siguiente acción. Después de compactar, lee ese punto de reanudación y el plan del frente. Entrega `03-Implementation-Report.md` con resultados, bloqueos y refactors propuestos. Registra `checkout_head` y `plan_digest`. Libera el escritor tras detenerlo.
4. El coordinador espera resultados o bloqueos después de despachar. Si T3 no puede crear un worktree aislado, conserva el plan aprobado y reporta el bloqueo. Los hilos de verificación independientes se reservan para pruebas expresamente solicitadas.

### Permisos de los implementadores

`permissions.mode` vale `auto` por defecto. Usa un hilo orquestador de T3 en Auto
para que Codex pueda aplicar su revisión automática. Para OpenCode y Pi el despacho
solicita explícitamente **Auto-accept edits**. Usa las herramientas nativas de lectura y
edición y agrupa los comandos de TDD autorizados cuando el proveedor aún solicite permiso.
Si cambias el valor a `supervised`, abre el hilo padre en **Supervised**. El resolver
solicitará aprobación para las etapas delegadas. Comprueba el modo efectivo y las
capacidades del servidor antes de arrancar los agentes.
Las migraciones, la ampliación de alcance, los cambios de contratos y las operaciones Git
sensibles siguen la política de aprobación.

T3 ofrece revisión automática de comandos Auto en Codex. En OpenCode y Pi,
**Auto-accept edits** cubre ediciones y puede seguir pidiendo permiso para comandos. Para OpenCode 2, el
[ejemplo de permisos](../../templates/project-workflow/opencode-routine-permissions.json)
muestra cómo autorizar solo inspecciones Git concretas mediante la política nativa del proyecto.
Integrar esas reglas en una configuración existente requiere conservar sus reglas más restrictivas.
[Modos de T3](https://t3.codes/docs/permission-modes) · [Permisos de Pi](https://t3.codes/docs/providers-pi) · [Permisos de OpenCode](https://opencode.ai/docs/permissions/)

## 3. Releva un solo worktree si se agota una cuota

### Cambia de modelo dentro del mismo harness

El harness autentica y descubre modelos. Talented Lab decide qué rutas se pueden usar con los datos del perfil. T3 aplica el cambio de modelo o el handoff en el worktree correspondiente.

Para configurar una cadena, autoriza los IDs exactos en `profiles.<perfil>.<harness>`. Define la primera opción en `defaults` y pon los siguientes IDs en orden en `fallbacks.<perfil>.<harness>`. Por ejemplo, un modelo de OpenRouter como principal en Pi, uno de Groq como primer respaldo y uno de NVIDIA NIM como segundo respaldo cuando ya esté autenticado y visible. Agregar proveedores a Pi amplía el catálogo. Agregar modelos a `enabledModels` solo cambia la selección y la rotación manual. [Configuración de Pi](https://docs.earendil.com/pi/latest/settings) · [Credenciales de Pi](https://docs.earendil.com/pi/latest/providers)

Ante un 402 con `in_flight_budget_exhausted`, OpenRouter indica que solicitudes activas o en liquidación ocupan el presupuesto temporal. Si decides conservar OpenRouter, respeta `Retry-After` cuando aparezca. Si el frente debe continuar, el orquestador busca el siguiente modelo visible y autorizado. Comprueba el ID exacto de la sesión, incluida la variante `:free` si corresponde. [Límites de OpenRouter](https://openrouter.ai/docs/api_reference/limits)

```sh
python scripts/workflow.py next-model --profile PERFIL --harness pi --failed ID_FALLIDO --visible-catalog CATALOGO.json
```

Repite `--failed` con cada ID agotado durante ese relevo para impedir ciclos. Usar otro proveedor en T3 puede requerir un handoff portable. Detén al agente fallido, conserva el worktree, TODO y permisos, y verifica que el otro frente siga de forma independiente. Este relevo lo coordina el orquestador cuando recibe el fallo. [Sesiones de Pi en T3](https://t3.codes/docs/providers-pi)

### Releva el frente a otro harness

El resolver propone el siguiente harness de la configuración de roles. Con los roles iniciales, un frente de OpenCode pasa a Pi y un frente de Pi puede pasar a Codex si su modelo está autorizado en el perfil. Detén y libera al escritor anterior antes del relevo. El otro worktree conserva su progreso.

Pide `HANDOFF.md` 1.1 con `from_harness`, tareas terminadas y pendientes, archivos cambiados y pruebas. Tras detener y liberar al escritor, ejecuta `snapshot --task ID-TAREA` en la rama afectada y copia su digest al handoff. Desde ese mismo worktree, `prepare --task ID-TAREA --stage resume --claim` verifica la autorización y los cambios y selecciona al siguiente harness. Mantén un solo escritor por worktree.

## 4. Integra, revisa e itera

1. De regreso en el worktree de integración, ejecuta `check-integration --task ID-TAREA --slice-project "RUTA_FRENTE_1" --slice-project "RUTA_FRENTE_2"`. Este comando verifica commits, alcance, checklist y TDD de cada rama. `prepare --stage integrate` prepara la revisión de integración de Codex.
2. Revisa los commits exactos registrados y autoriza el merge. Integra ambas ramas en el worktree de integración, ejecuta los tests del conjunto y registra el resultado con `checkout_head` igual al commit integrado. Todavía queda por revisar antes de publicar en `develop`.
3. Tras integrar los frentes, Codex revisa ambos reportes de TDD y hace `review` en solo lectura sobre el resultado ejecutable, dentro del mismo ciclo autorizado. Usa el servidor local o la previsualización acordada y captura evidencia de interacción. Si la compilación falla, registra el fallo y prueba la alternativa aprobada. Omite Live Review solo si el plan registra la exclusión explícita.
4. Inicia `triage` con Codex. Pide defectos reproducibles, recomendaciones y dudas o decisiones de refactorización. Codex prepara el resumen y un prompt de corrección para el alcance confirmado. Si apruebas correcciones, registra la aprobación de la corrección con `approve --gate B --confirm` y usa `prepare --stage fix --claim` con el harness autorizado. Libera el escritor y repite las pruebas y revisión afectadas.
5. Prepara `closeout`. Revisa el resultado y autoriza el avance a `develop` y la publicación cuando corresponda a ese proyecto.

## Artefactos locales y documentación duradera

El coordinador registra `Results-and-Recommendations.md` incluso cuando el cambio cumple
todos los criterios, hay recomendaciones opcionales o Live Review quedó parcial o bloqueado.
El informe enlaza a la evidencia disponible y deja los criterios pendientes visibles. Una
corrección obligatoria o una refactorización respaldada por un defecto se distingue de una
mejora opcional. Usa `record-results` tras triage o al informar un bloqueo de verificación.
El [preset de triage](../../presets/05-review-triage.md) describe la entrada y el brief de salida.
La [guía de prompting](prompting.md) describe qué contexto entregar a cada harness.


Cada worktree tiene su propio `.workflow/runs/<TASK-ID>/`. Dos ramas pueden usar el
mismo ID y el mismo nombre `TODO.md` sin escribir sobre el mismo archivo. El autor de
cada frente actualiza su checklist e informe. Para integrar, `check-integration` lee
los dos directorios locales, contrasta el plan y las pruebas y registra los commits
que se revisaron. Para un relevo, el siguiente harness abre el mismo worktree y
compara `HANDOFF.md` con el checkout y la aprobación. La coordinación usa esos
artefactos y las transiciones que supervisas en T3.

El resolver registra la exclusión local antes de preparar una corrida.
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

El [diagrama y la descripción de componentes](../../README.md#flujo-de-trabajo) están en el README.
