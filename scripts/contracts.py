"""Validate workflow artifacts and the relationships JSON Schema cannot express."""

import json
import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
TASK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
REVIEW_HEADINGS = ("Environment", "Flows covered", "Findings", "Not tested")
REVIEW_SECTION_IDS = ("environment", "flows", "findings", "not-tested")
PLAN_HEADINGS = (
    "Contextualización", "Requerimientos", "Diagnóstico del estado actual",
    "AGENTS.md leídos y skills", "Resultados esperados", "Pruebas de compilación",
    "Pruebas unitarias", "Pruebas de integración", "Pruebas E2E",
    "Pruebas visuales mediante Playwright", "Criterios de aceptación",
    "Decisiones arquitectónicas pendientes", "Riesgos y estrategia de mitigación",
)
PLAN_SECTION_IDS = (
    "context", "requirements", "current-state", "instructions", "outcomes", "build-tests",
    "unit-tests", "integration-tests", "e2e-tests", "visual-tests", "acceptance", "decisions", "risks",
)
OPERATION_HEADINGS = ("Skills elegidas", "Descripción del cambio requerido",
                      "Archivos y/o módulos involucrados", "Justificación")
OPERATION_SECTION_IDS = ("skills", "change", "files", "rationale")
SECTION_MARKER = re.compile(r"^(.+?)\s+<!-- lab:([a-z0-9-]+) -->$")


class WorkflowError(Exception):
    """An unmet workflow precondition."""


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        if len(keys) != len(set(keys)):
            raise WorkflowError("Duplicate YAML mapping key.")
        return super().construct_mapping(node, deep=deep)


def load_yaml(text):
    return yaml.load(text, Loader=UniqueKeyLoader)


def validate(name, value):
    schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda e: e.json_path)
    if errors:
        error = errors[0]
        raise WorkflowError(f"{name} {error.json_path}: {error.message}")
    return value


def markdown(path, schema=None):
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise WorkflowError(f"{path.name}: expected YAML frontmatter.")
    end = lines.index("---", 1)
    data = load_yaml("\n".join(lines[1:end]))
    if not isinstance(data, dict):
        raise WorkflowError(f"{path.name}: expected a YAML mapping.")
    return (validate(schema, data) if schema else data), "\n".join(lines[end + 1:])


def headings(body, required, section_ids):
    found = set()
    tagged = set()
    for title in re.findall(r"^#{1,6} (.+)$", body, re.MULTILINE):
        marker = SECTION_MARKER.fullmatch(title)
        if marker:
            found.add(marker[1])
            tagged.add(marker[2])
        else:
            found.add(title)
    missing = [title for title, key in zip(required, section_ids) if title not in found and key not in tagged]
    if missing:
        raise WorkflowError("Missing headings: " + ", ".join(sorted(missing)))


def task_artifact(run, filename, schema, task_id):
    data, body = markdown(run / filename, schema)
    if data["task_id"] != task_id:
        raise WorkflowError(f"{filename}: task ID differs from the run.")
    return data, body


def check_plan(run, task_id):
    plan, body = task_artifact(run, "02-Implementation-Plan.md", "implementation-plan", task_id)
    if plan["schema_version"] == "1.1":
        headings(body, PLAN_HEADINGS, PLAN_SECTION_IDS)
        operations = re.split(r"^## (?:Detalle Operativo \d+ - .+|.+ <!-- lab:operation -->)$",
                              body, flags=re.MULTILINE)[1:]
        if not operations:
            raise WorkflowError("Add at least one operation heading with the lab:operation marker.")
        for operation in operations:
            headings(operation, OPERATION_HEADINGS, OPERATION_SECTION_IDS)
    return plan


def check_review(run, task_id):
    raw = json.loads((run / "live-review.json").read_text(encoding="utf-8"))
    report = validate("live-review", raw)
    if report["task_id"] != task_id:
        raise WorkflowError("Live Review task ID differs from the run.")
    ids = [finding["finding_id"] for finding in report["findings"]]
    if len(ids) != len(set(ids)):
        raise WorkflowError("Duplicate Live Review finding IDs.")
    body = (run / "04-Live-Review.md").read_text(encoding="utf-8")
    headings(body, REVIEW_HEADINGS, REVIEW_SECTION_IDS)
    if set(re.findall(r"\bLR-[0-9]{3,}\b", body)) != set(ids):
        raise WorkflowError("Live Review Markdown and JSON finding IDs differ.")
    evidence_dir = run / "evidence"
    if evidence_dir.is_symlink() or evidence_dir.resolve().parent != run.resolve():
        raise WorkflowError("Evidence directory must be local to this run.")
    for finding in report["findings"]:
        for ref in finding["evidence"]:
            target = (run / ref).resolve()
            if "\\" in ref or ":" in ref or not target.is_relative_to(evidence_dir.resolve()) or not target.is_file():
                raise WorkflowError(f"Invalid or missing evidence: {ref}")
    return {finding["finding_id"]: finding["classification"] for finding in report["findings"]}
