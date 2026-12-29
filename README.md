# talented-lab

Talented Lab coordina un flujo de desarrollo en T3 Code. Parte de un brief, divide la implementación entre dos harnesses configurados y entrega evidencia de qué se verificó antes de sincronizar los cambios.

## Instalación en el host de T3

Necesitas Git y Python 3.10 o posterior en la máquina donde corre el servidor de T3. Puedes usar T3 en ese equipo o conectarte a un servidor remoto. En Fedora, puedes usar el AppImage o el servidor CLI de T3. [Instalación de T3](https://t3.codes/docs/install)

```sh
git clone https://github.com/DieselAponte/talented-lab.git
cd talented-lab
```

| Host | Comando |
| --- | --- |
| Fedora, otras distribuciones Linux y macOS | `python3 scripts/install.py` |
| Windows | `py -3 scripts/install.py` |

El asistente detecta T3 y los harnesses que estén en el PATH, indica si hay señales de credenciales locales, prepara el entorno virtual, instala las dependencias y registra `/talented-lab`. Puedes usar `--check` para ver el diagnóstico sin instalar o `--apply` para instalar sin el diálogo inicial. El asistente usa directamente el Python del entorno virtual. No requiere PowerShell, activar el entorno ni usar privilegios de administrador. Si tu instalación de Debian o Ubuntu no incluye `venv`, instala `python3-venv` con el gestor de paquetes y vuelve a ejecutar el asistente. [Entornos virtuales en Fedora](https://developer.fedoraproject.org/tech/languages/python/multiple-pythons.html)

Si ya tienes proveedores configurados, conserva las sesiones existentes. Si quieres conectar uno desde el asistente, usa la opción interactiva o pasa `--connect pi`, `--connect opencode` o `--connect codex`. La autenticación la solicita el harness. Las claves se quedan en su almacén nativo o en la configuración de la instancia de T3. Algunas instalaciones administradas por T3 están fuera del PATH. En ese caso, verifica las instancias y actualiza sus catálogos desde **T3 → Settings → Providers**.

La plantilla pública deja vacías las autorizaciones de modelos. En el host, copia los IDs exactos que ves en T3 a `settings.local.json` o autorízalos en la primera tarea. Para hacerlo por CLI desde un catálogo observado, usa `--profile PERFIL --catalog CATALOGO.json --model HARNESS=ID`. El catálogo es un objeto JSON con una lista de IDs por harness. Conserva el checkout y su entorno virtual en la misma ubicación. Si el lanzador todavía no aparece, reinicia la sesión del agente.

## Iniciar una tarea

Abre el proyecto en T3 con el harness orquestador compatible con el lanzador. Escribe `/talented-lab`, selecciona la skill y, a continuación, escribe tu prompt con el contexto y los requerimientos. Si el selector de comandos oculta las skills, usa `$talented-lab`. Al cambiar de proyecto, abre su hilo e invoca el stack de la misma forma.

El primer turno enlaza la auditoría y el Implementation Plan, resume los requisitos, muestra la división de trabajo y señala las preguntas abiertas. El brief indica qué etapas están hechas, en proceso o pendientes. Resuelve las preguntas y aprueba el plan en el mismo hilo para iniciar la ejecución. El orquestador coordina las etapas restantes y te consulta cuando haya una decisión de alcance, una corrección que aprobar o una operación Git que autorizar.

## Flujo de trabajo

~~~mermaid
flowchart TD
    A["T3 · invocar /talented-lab y escribir el brief"] --> B["Orquestador · explorar código, instrucciones y comandos del proyecto"]
    B --> C["Auditar estado actual, brechas y criterios de aceptación"]
    C --> D["Implementation Plan · alcance, dos frentes, hitos y pruebas"]
    D --> E{"¿Plan aprobado y modelos disponibles?"}
    E -->|Preguntas o configuración pendiente| D
    E -->|Sí| F["T3 · delegar ambos frentes en paralelo"]
    F --> G["Harness configurado · frente 1 en su worktree"]
    F --> H["Harness configurado · frente 2 en su worktree"]
    G --> I["Implementar o refactorizar · actualizar TODO y ejecutar TDD"]
    H --> I
    I -->|Cuota o bloqueo de proveedor| J["Registrar avance y relevar solo el frente afectado"]
    J -->|Ruta autorizada disponible| I
    J -->|Sin ruta disponible| M["Advisory Loop · resultados y pendientes"]
    I -->|Ambos informes disponibles| K["Verificar alcance, commits y pruebas · integración autorizada"]
    K --> L["Live Review · ejecutar el resultado y capturar evidencia"]
    L --> M
    M --> N{"¿Resultado aceptado o corrección aprobada?"}
    N -->|Corrección aprobada| O["Actualizar el alcance de la corrección y ejecutar pruebas afectadas"]
    O --> L
    N -->|Resultado aceptado| P["Documentar resultados y sincronizar la rama autorizada"]
    N -->|Evidencia o decisión pendiente| Q["Entregar informe parcial y esperar solo la decisión pendiente"]
~~~

| Componente | Operaciones y entregables |
| --- | --- |
| **T3 Code** | Abre el hilo del proyecto, expone los modelos y permisos efectivos, ejecuta delegaciones y muestra resultados y solicitudes de aprobación. |
| **Lanzador y orquestador** | Lee las instrucciones del proyecto, prepara la auditoría y el plan, verifica ambos frentes y delega después de la aprobación. Espera los resultados de los implementadores antes de integrar y revisar. |
| **Harnesses de implementación** | Trabajan en paralelo, con un escritor por worktree. Implementan o refactorizan, ejecutan las pruebas unitarias y de integración y registran hitos, resultados y bloqueos. |
| **Resolver y worktrees** | Vinculan cada frente con el plan, su rama y su commit base. Guardan `TODO.md`, informes y `HANDOFF.md` bajo `.workflow/`. La exclusión local de Git se registra automáticamente. |
| **Integración y Live Review** | Comprueban los informes y cambios de ambas ramas, ejecutan las pruebas del conjunto y revisan el resultado integrado. Según el proyecto, usan Playwright, capturas u otra evidencia definida en el plan. |
| **Advisory Loop y cierre** | Entregan resultados por criterio, defectos reproducibles, mejoras opcionales y evidencia pendiente. Una corrección aprobada vuelve a pruebas y revisión. El cierre conserva la documentación duradera y sincroniza la rama cuando se autoriza. |

La [guía de operación](docs/operations/supervised-t3.md) reúne los comandos de diagnóstico, los artefactos y el procedimiento de relevo.

## Configuración del host

[`settings.json`](settings.json) da los valores iniciales. `settings.local.json` guarda los ajustes del host y está excluido de Git.

| Campo | Uso |
| --- | --- |
| `pipeline` y `roles` | Consultar el flujo y ver qué harness tiene asignado cada rol. |
| `models` | Indicar la preferencia general por harness. |
| `profiles` y `defaults` | Autorizar IDs exactos por perfil y elegir el modelo inicial. Puedes agregar perfiles propios y nombrarlos en el prompt. Selecciona el valor inicial mediante `default_profile`, que viene en `personal`. |
| `fallbacks` | Ordenar modelos de respaldo por perfil y harness. El relevo usa los IDs que también estén autorizados en `profiles` y visibles en T3. |
| `permissions.mode` | `auto` por defecto. El modo efectivo depende del hilo padre y de las capacidades del harness. La aceptación automática de ediciones aún puede pedir permisos para comandos. Para supervisar las operaciones delegadas, selecciona `supervised` y abre el hilo padre en Supervised. |

Los perfiles separan **qué datos puedes enviar y qué modelos pueden recibirlos**. Puedes usar `personal` para tu propio software, robótica, electrónica o escenas 3D. Usa `work` para materiales del empleador o de clientes. Un mismo modelo puede figurar en ambos si está aprobado para los dos. Un proyecto puede declarar su perfil en sus instrucciones y tú puedes indicarlo en el prompt. Usa la [plantilla de perfil](templates/profiles.example.json) para separar, por ejemplo, un cliente o un proyecto local. Copia sus tres bloques a la configuración del host y sustituye los IDs de ejemplo.

Los modelos y proveedores se eligen por perfil. Los roles de ejecución se pueden reasignar entre los tres harnesses que admite el resolver, con dos harnesses distintos para los frentes en paralelo. El registro de la skill sigue usando el catálogo de Codex en T3.

~~~sh
python scripts/workflow.py show-settings
python scripts/workflow.py configuration --profile work
~~~

`configuration` verifica la política local. La disponibilidad y autenticación se comprueban en T3 con su catálogo observado.

El código y la documentación se pueden usar, modificar y redistribuir bajo la [licencia MIT](LICENSE).
