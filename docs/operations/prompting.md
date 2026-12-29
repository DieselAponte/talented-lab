# Instrucciones para Codex, OpenCode y Pi

El prompt de cada etapa lleva el objetivo, el worktree, el alcance, las restricciones, las referencias necesarias y cómo comprobar el resultado. Las reglas del proyecto viven en sus instrucciones locales. La skill aporta el procedimiento de la etapa. Los archivos de ejecución conservan las decisiones, los cambios y la evidencia.

| Etapa | Contexto mínimo | Señal de término |
| --- | --- | --- |
| Codex · plan | Solicitud, reglas locales, decisiones y módulos que intervienen. Da al referente visual su viewport o escala esperada. | Plan con criterios comprobables y preguntas que bloquean decisiones reales. |
| OpenCode o Pi · implementación | Frente aprobado, archivos propios, contrato compartido y comandos de pruebas del proyecto. | Diff acotado, resultados de pruebas y bloqueos reproducibles. |
| Codex · Live Review | Diff integrado, resultados de TDD de ambos frentes, build o servidor local, datos de prueba y criterios. | Evidencia por escenario y registro de qué quedó sin comprobar. |
| Codex · triage y cierre | Diff integrado, criterios aprobados, reporte y evidencias. | Resultados vinculados al criterio, correcciones obligatorias y recomendaciones opcionales. |

Para una decisión abierta, usa el enfoque de dependencias de Matt Pocock. Busca respuestas en el proyecto y resuelve primero la decisión que condiciona a las demás. El flujo de talented-lab conserva una pregunta material por turno y un plan aprobado antes de escribir código. [Grill-me](https://github.com/mattpocock/skills/tree/main/skills/productivity/grill-me) · [Grilling](https://github.com/mattpocock/skills/tree/main/skills/productivity/grilling)

Para Codex, ajusta el esfuerzo de razonamiento a la incertidumbre. Una lectura inicial y una decisión arquitectónica pueden requerir niveles distintos. Delega frentes que tengan alcance y criterios independientes. Conserva en cada skill solo los pasos que cambian la ejecución y enlaza referencias que hagan falta en algunos casos. [Prompting GPT-6.2 en Codex](https://learn.chatgpt.com/guides/prompting-gpt-6-2-astra) · [Skills y contexto en Codex](https://learn.chatgpt.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)

En OpenCode usa las instrucciones del agente y sus permisos nativos para distinguir planificación de ejecución. Carga la skill adecuada cuando haga falta y entrega el encargo acotado, con las rutas y el criterio de parada. [Agentes en OpenCode](https://opencode.ai/docs/agents/) · [Skills en OpenCode](https://opencode.ai/docs/skills/)

En Pi mantén separadas la plantilla que expande el encargo y la skill que guía su ejecución. Declara cómo comprobar cada resultado y qué debe devolver el agente si el proyecto carece del navegador, entorno o extensión necesarios. [Contexto, plantillas y skills de Pi](https://github.com/earendil-works/pi/tree/main/packages/coding-agent)
