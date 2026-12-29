# Talented AI Stack

Flujo de desarrollo supervisado para T3 Code. Codex planifica, OpenCode y Pi implementan en worktrees distintos, Pi verifica el resultado integrado y Codex contrasta los hallazgos. Tú decides qué plan se ejecuta, qué cambios se integran y qué se publica.

La configuración se activa cuando preparas una etapa desde T3. Cada proyecto conserva sus instrucciones y sus skills locales. Puedes usar Codex, OpenCode y Pi directamente con su configuración habitual.

## 1. Prepara tu entorno

Necesitas Python 3.10 o posterior, Git y T3 Code. En el host de T3, verifica que puedas iniciar los harnesses que vas a usar y que sus modelos estén autorizados para los datos del proyecto.

```sh
git clone https://github.com/DieselAponte/Talented-AI-Stack.git
cd Talented-AI-Stack
python -m venv .venv
```

Activa el entorno con `.venv/Scripts/Activate.ps1` en PowerShell o `source .venv/bin/activate` en Bash y verifica el checkout.

```sh
python -m pip install -r requirements.txt
python scripts/workflow.py validate-source
python -m unittest discover -s evals -v
```

## 2. Inicia tu primera tarea en T3

1. Abre tu proyecto en T3 y selecciona un worktree de integración basado en la rama acordada por tu equipo.
2. Añade `/.workflow/` al `.gitignore` de **ese proyecto**. Crea `.workflow/runs/ADMIN-001/` en el worktree de integración. Copia la [plantilla de solicitud](templates/project-workflow/00-request.md) como `00-request.md` y completa el objetivo, los límites, el perfil de datos y la aceptación.
3. Copia el [ejemplo de routing](templates/project-workflow/routing.example.yml) a un archivo local fuera del proyecto y agrega los IDs de modelo aprobados en T3.
4. En el terminal de ese worktree, ejecuta el resolver del checkout de Talented AI Stack. Usa el Python del entorno virtual que acabas de preparar. Sustituye las dos rutas de ejemplo por las del host de T3.

```sh
python "RUTA_AL_STACK/scripts/workflow.py" prepare --task ADMIN-001 --stage plan --routing "RUTA_AL_ROUTING"
```

Abre un hilo supervisado con el harness y el modelo que aparecen en la salida. Pega el mensaje preparado en T3.

> Quiero un dashboard administrativo y una entidad de venta. Define primero el contrato de datos. Propón qué archivos y pruebas corresponden a frontend y backend, qué queda fuera y qué decisiones necesitan mi aprobación.

## 3. Del plan a la revisión

| Etapa | Qué haces en T3 |
| --- | --- |
| Plan y Gate A | Codex propone alcance, pruebas y división de trabajo. Revisas y apruebas el plan. |
| Implementación | Abres OpenCode y Pi en worktrees distintos. Cada frente tiene rutas, TODO y TDD propios. |
| Relevo | Si se detiene un escritor, registras su handoff y reanudas solo ese worktree con el siguiente harness. |
| Integración | Compruebas los commits y las pruebas, autorizas la integración y verificas el resultado conjunto. |
| Live Review y Gate B | Pi recoge evidencia. Codex verifica hallazgos y prepara el prompt de corrección. Tú decides qué se corrige y cuándo se publica. |

Los comandos de cada etapa y el diagrama están en la [guía de operación de T3](docs/operations/supervised-t3.md).

## Qué se comparte entre worktrees

Cada worktree tiene su propia carpeta `.workflow/`. El operador vincula las tareas a un plan aprobado y el resolver lee los informes de cada worktree antes de integrar. Un relevo reutiliza el `HANDOFF.md` y el checkout del frente afectado. Git lleva los cambios de aplicación, pruebas y documentación duradera. La [guía de artefactos](docs/operations/supervised-t3.md#artefactos-locales-y-documentación-duradera) detalla qué revisar y copiar a `docs/` cuando corresponde.

## Estado y licencia

Versión inicial. Las pruebas sintéticas del resolver se han ejecutado en Windows y Ubuntu WSL. La validación integral con sesiones autenticadas en T3 y la comprobación en Fedora están pendientes.

El código y la documentación se pueden usar, modificar y redistribuir bajo la [licencia MIT](LICENSE).
