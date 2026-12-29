# Cambios

## En desarrollo

- Perfil `personal` predeterminado, plantilla para perfiles propios y configuración de modelos sin rutas preautorizadas en instalaciones nuevas.
- Asistente de instalación para Windows, Linux y macOS con detección de harnesses, acceso al inicio de sesión nativo y entorno virtual sin activación manual.
- README con instalación, punto de entrada único y diagrama por componentes. Selección ordenada de modelos de respaldo por perfil, según las autorizaciones y el catálogo visible en T3.
- Configuración central por host para perfiles, roles, modelos, pipeline y permisos Auto o Supervised. Migración de preferencias YAML existentes.

- OpenCode y Pi implementan y prueban en paralelo con hitos persistentes. Codex realiza Live Review.
- Preflight de despacho para los dos frentes, preferencias locales de modelos por perfil y solicitud de autoaceptación de ediciones en los hilos de implementación.

- Informe de resultados visible en el cierre y ante bloqueos de verificación. Separa criterios verificados, fallidos y pendientes, y distingue correcciones, refactorizaciones y recomendaciones.
- Grill-me ordena las decisiones por dependencias. La guía de prompting documenta el contexto por etapa para Codex, OpenCode y Pi.

- Nombre de proyecto actualizado a talented-lab.
- Inicio de tareas sin editar el .gitignore del proyecto. El resolver usa las exclusiones locales de Git compartidas por los worktrees.
- Los roles y modelos autorizados se leen de models/model-routing.yml de forma predeterminada.
- El cierre registra evidencia por criterio, TDD adapta sus pasos al tipo de cambio y el handoff indica el motivo del relevo.
- Lanzador de invocación explícita para los hilos Codex de T3 e inicio del plan desde una solicitud en un solo paso del resolver.
- Brief de planeación con enlaces, requisitos, estados y reparto por agente. Los metadatos de ejecución quedan en los artefactos.
- Implementación directa desde el worktree que delega T3, diagnóstico de modelos y Live Review en el ciclo aprobado de pruebas.

- Activación por tarea desde T3, con política y skills compartidas en una única fuente.
- Ejecución paralela en worktrees de OpenCode y Pi. Cada rama recibe su propio alcance, checklist y TDD.
- Relevo explícito de OpenCode a Pi y de Pi a Codex con GPT, limitado al worktree afectado.
- Integración verificada por commit, Live Review con Pi y triage con Codex antes del avance autorizado a develop.
