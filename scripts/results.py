"""Publish a run's evidence-backed outcome, including incomplete reviews."""

import json

from contracts import WorkflowError, check_review, validate

INPUT_ARTIFACTS = ("02-Implementation-Plan.md", "03-Implementation-Report.md",
                   "04-Live-Review.md", "live-review.json")
REPORT = "Results-and-Recommendations.md"
RECEIPT = "results.json"
VERDICTS = {
    "es": ("Cumple todos los criterios aprobados", "Requiere correcciones", "Quedan verificaciones pendientes"),
    "en": ("Meets all approved criteria", "Corrections required", "Verification is incomplete"),
}


def fingerprints(run, digest_files):
    return {name: digest_files(run.artifact(name)) for name in INPUT_ARTIFACTS
            if (run.path / name).exists()}


def record(run, data, digest_files, atomic_write):
    validate("results-input", data)
    if run.writer.exists():
        raise WorkflowError("Release the writer before recording results.")
    plan = run.plan()
    run.approval("A")
    review = data["review"]
    review_enabled = plan.get("live_review", {}).get("enabled", True)
    if (review == "skipped") == review_enabled:
        raise WorkflowError("Review status must match the scope approved in the plan.")
    if review in {"partial", "blocked"} and not data.get("gap", "").strip():
        raise WorkflowError("Describe why Live Review could not be completed.")
    criteria = plan["definition_of_done"]
    status = {entry["number"]: entry for entry in data["criteria"]}
    if len(status) != len(data["criteria"]) or set(status) != set(range(1, len(criteria) + 1)):
        raise WorkflowError("Report each approved criterion exactly once.")
    if any(not item["evidence"].strip() for item in status.values()):
        raise WorkflowError("Describe the test evidence or the reason a criterion is unverified.")

    inputs = fingerprints(run, digest_files)
    findings = []
    if review == "completed" or (review != "skipped" and {"04-Live-Review.md", "live-review.json"} <= inputs.keys()):
        try:
            classifications = check_review(run.path, run.task_id)
        except (WorkflowError, ValueError) as error:
            if review == "completed":
                raise
            classifications = {}
            data = {**data, "gap": f"{data['gap']} ({error})"}
        if review == "completed" and "unclassified" in classifications.values():
            raise WorkflowError("Codex must classify each finding before completing the review.")
        if classifications:
            findings = json.loads(run.artifact("live-review.json").read_text(encoding="utf-8"))["findings"]
    if review == "completed" and "03-Implementation-Report.md" not in inputs:
        raise WorkflowError("Attach the implementation and test report before completing the review.")

    confirmed = [item for item in findings if item["classification"] == "confirmed_defect"]
    recommendations = [item for item in findings if item["classification"] == "recommendation"]
    pending = [item for item in findings if item["classification"] in {"inconclusive", "unclassified"}]
    refactors = data.get("refactors", {})
    if set(refactors) - {item["finding_id"] for item in confirmed}:
        raise WorkflowError("Required refactors must reference confirmed findings.")
    if confirmed or any(item["status"] == "failed" for item in status.values()):
        outcome = 1
    elif pending or review in {"partial", "blocked"} or any(item["status"] != "verified" for item in status.values()):
        outcome = 2
    else:
        outcome = 0

    language = data.get("language", "es")
    spanish = language == "es"
    labels = {
        "verified": ("Verificado", "Verified"),
        "failed": ("Falló", "Failed"),
        "not_verified": ("Sin verificar", "Not verified"),
        "completed": ("Completada", "Completed"),
        "partial": ("Parcial", "Partial"),
        "blocked": ("Bloqueada", "Blocked"),
        "skipped": ("Excluida en el plan aprobado", "Excluded by the approved plan"),
    }
    def label(key):
        return labels[key][0 if spanish else 1]

    lines = [
        "# Resultados y recomendaciones" if spanish else "# Results and recommendations",
        "", f"**{VERDICTS[language][outcome]}.**", "",
        f"**Live Review** — {label(review)}.", data.get("gap", ""), "",
        "## Criterios de aceptación" if spanish else "## Acceptance criteria", "",
    ]
    for number, text in enumerate(criteria, 1):
        item = status[number]
        lines.append(f"- **{label(item['status'])}** — {text}. {item['evidence']}")
    sections = (
        ("Correcciones requeridas" if spanish else "Required corrections", confirmed),
        ("Recomendaciones opcionales" if spanish else "Optional recommendations", recommendations),
        ("Hallazgos pendientes de comprobar" if spanish else "Unresolved findings", pending),
    )
    for title, items in sections:
        lines.extend(["", f"## {title}", ""])
        for item in items:
            identifier = item["finding_id"]
            detail = item.get("recommended_action") or item["actual"]
            if identifier in refactors:
                tag = "Refactorización requerida" if spanish else "Required refactor"
                detail = f"{tag}. {refactors[identifier]}"
            lines.append(f"- {identifier} — {item['title']}. {detail}")
        if not items:
            lines.append("Ninguna entrada registrada." if spanish else "No entries recorded.")
    for path in (*INPUT_ARTIFACTS[1:], "Results-Refactor-required.md", "Fix-Plan.md", "fix-prompt.md"):
        if (path in inputs or (confirmed and (run.path / path).is_file())) and path != "live-review.json":
            lines.append(f"\n- [{path}]({path})")
    markdown = ("\n".join(lines).rstrip() + "\n").encode()
    atomic_write(run.path / REPORT, markdown)
    receipt = {
        "task_id": run.task_id, "checkout_head": run.base, "checkout_digest": run.snapshot(),
        "inputs": inputs, "report_digest": digest_files(run.artifact(REPORT)),
        "outcome": ("verified", "corrections_required", "verification_pending")[outcome], "review": review,
        "confirmed_fixes": [item["finding_id"] for item in confirmed],
        "required_refactors": sorted(refactors),
    }
    atomic_write(run.path / RECEIPT, (json.dumps(receipt, indent=2) + "\n").encode())
    return {"report": str(run.artifact(REPORT)), **receipt}


def verify(run, digest_files):
    receipt = json.loads(run.artifact(RECEIPT).read_text(encoding="utf-8"))
    if (receipt["task_id"] != run.task_id or receipt["checkout_head"] != run.base
            or receipt["checkout_digest"] != run.snapshot()
            or receipt["inputs"] != fingerprints(run, digest_files)
            or receipt["report_digest"] != digest_files(run.artifact(REPORT))):
        raise WorkflowError("Results are stale. Record them again from the current evidence.")
    return receipt
