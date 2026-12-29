"""Bind an approved task to independent slices and verify their integration."""

import json
from pathlib import PurePosixPath

import yaml

from contracts import TASK_ID, WorkflowError, task_artifact


def slices(plan):
    result = plan.get("work_slices", [])
    seen_ids = set()
    seen_branches = set()
    owned = []
    for item in result:
        if not TASK_ID.fullmatch(item["id"]) or item["id"].lower() in seen_ids:
            raise WorkflowError("Each work slice needs a unique portable ID.")
        if item["branch"].lower() in seen_branches:
            raise WorkflowError("Each work slice needs a separate branch.")
        seen_ids.add(item["id"].lower())
        seen_branches.add(item["branch"].lower())
        for path in item["paths"]:
            parts = path.rstrip("/").split("/")
            if any(part in {"", ".", ".."} for part in parts) or any(
                c in path for c in "\\:*?"
            ) or parts[0].lower() in {".git", ".workflow"}:
                raise WorkflowError(f"Invalid owned path: {path}")
            normalized = str(PurePosixPath(path)).lower()
            if any(normalized == old or normalized.startswith(old + "/")
                   or old.startswith(normalized + "/") for old in owned):
                raise WorkflowError(f"Overlapping work-slice scope: {path}")
            owned.append(normalized)
    return result


def payload(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def belongs(path, scopes):
    return any(path == item or (item.endswith("/") and path.startswith(item)) for item in scopes)


def dirty_paths(git, root, base):
    changed = git(root, "diff", "--no-renames", "--name-only", "-z", base, "--", ".", ":(exclude).workflow")
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted({raw.decode("utf-8", errors="surrogateescape") for raw in
                   (changed + untracked).split(b"\0") if raw and not raw.startswith(b".workflow/")})


def same_repository(git, source, target):
    common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    if source.root == target.root or git(source.root, *common) != git(target.root, *common):
        raise WorkflowError("Each slice needs a separate worktree of the same repository.")


def bind(source, child, slice_id, git, atomic_write, digest_files, *, adopt_branch=False):
    receipt = source.approval("A")
    options = [item for item in slices(source.plan()) if item["id"] == slice_id]
    if len(options) != 1:
        raise WorkflowError("Slice is absent from the approved plan.")
    option = options[0]
    same_repository(git, source, child)
    if child.base != receipt["base_commit"] or (not adopt_branch and child.branch != option["branch"]):
        raise WorkflowError("Slice branch or base differs from the approved plan.")
    if child.path.exists() or child.writer.exists() or dirty_paths(git, child.root, child.base):
        raise WorkflowError("Bind a clean worktree with no previous state for this run.")
    child.exclude_run_state()
    if child.branch != option["branch"]:
        git(child.root, "switch", "-c", option["branch"])
        child.branch = option["branch"]
    child.path.mkdir(parents=True, exist_ok=False)
    plan = source.plan()
    task_digest = digest_files(source.artifact("00-request.md"))
    subset = {key: value for key, value in plan.items() if key not in {
        "schema_version", "work_slices", "blocking_questions", "gate_a", "scope", "files",
        "open_questions", "test_strategy", "definition_of_done", "validation_commands",
    }}
    subset.update(schema_version="1.0", gate_a="approved", scope=option["todo"],
                  files=option["paths"], open_questions=[], test_strategy=option["checks"],
                  validation_commands=option["checks"], definition_of_done=option["checks"])
    plan_text = "---\n" + yaml.safe_dump(subset, sort_keys=False, allow_unicode=True) + "---\n"
    task, _ = task_artifact(source.path, "00-request.md", "task", source.task_id)
    task.pop("implementation_harnesses", None)
    task.update(title=option["id"], objective=". ".join(option["todo"]), acceptance_criteria=option["checks"])
    request = "---\n" + yaml.safe_dump(task, sort_keys=False, allow_unicode=True) + "---\n"
    atom = {
        "parent_worktree": str(source.root), "parent_plan_digest": receipt["plan_digest"],
        "parent_request_digest": task_digest, "slice": option,
    }
    atomic_write(child.path / "00-request.md", request.encode())
    atomic_write(child.path / "02-Implementation-Plan.md", plan_text.encode())
    checks = "\n".join(f"- [ ] {line}" for line in option["checks"])
    todos = "\n".join(f"- [ ] {line}" for line in option["todo"])
    atomic_write(child.path / "TODO.md", (
        f"# {option['id']}\n\n## Hitos de implementación\n\n{todos}\n\n"
        f"## Pruebas unitarias y de integración\n\n{checks}\n\n"
        "## Punto de reanudación\n\n"
        "- Último hito completado: ninguno.\n"
        "- Evidencia o resultado de la última prueba: pendiente.\n"
        "- Siguiente acción: primer hito del plan aprobado.\n"
        "- Bloqueos y decisiones pendientes: ninguno registrado.\n"
    ).encode())
    gate = child.approval_candidate("A")
    atom["slice_plan_digest"] = gate["plan_digest"]
    atom["slice_request_digest"] = digest_files(child.artifact("00-request.md"))
    atomic_write(child.path / "assignment.json", payload(atom))
    atomic_write(child.path / "gate-a.json", payload(gate))
    return option


def verify_assignment(run, make_run, digest_files, git):
    path = run.path / "assignment.json"
    if not path.exists():
        return None
    assignment = json.loads(run.artifact("assignment.json").read_text(encoding="utf-8"))
    parent = make_run(assignment["parent_worktree"], run.task_id)
    same_repository(git, parent, run)
    parent_approval = parent.approval("A")
    if (assignment["parent_plan_digest"] != parent_approval["plan_digest"]
            or assignment["parent_request_digest"] != digest_files(parent.artifact("00-request.md"))
            or assignment["slice_plan_digest"] != digest_files(run.artifact("02-Implementation-Plan.md"))
            or assignment["slice_request_digest"] != digest_files(run.artifact("00-request.md"))
            or assignment["slice"] not in slices(parent.plan())
            or assignment["slice"]["branch"] != run.branch):
        raise WorkflowError("Slice assignment differs from its approved source.")
    return assignment["slice"]


def review_heads(parent, children, git, make_run, digest_files):
    expected = {item["id"]: item for item in slices(parent.plan())}
    if not expected:
        raise WorkflowError("There are no approved parallel slices.")
    seen = {}
    for child in children:
        same_repository(git, parent, child)
        option = verify_assignment(child, make_run, digest_files, git)
        if not option or expected.get(option["id"]) != option or option["id"] in seen:
            raise WorkflowError("Slice does not match this approved integration plan.")
        raw = json.loads(child.artifact("assignment.json").read_text(encoding="utf-8"))
        if make_run(raw["parent_worktree"], parent.task_id).root != parent.root:
            raise WorkflowError("Slice points to another integration worktree.")
        gate = child.approval("A")
        origin = gate["base_commit"]
        if child.writer.exists() or dirty_paths(git, child.root, child.base):
            raise WorkflowError(f"Slice is busy or has uncommitted source changes: {child.branch}")
        git(child.root, "merge-base", "--is-ancestor", origin, child.base)
        changes = dirty_paths(git, child.root, origin)
        if not changes or any(not belongs(path, option["paths"]) for path in changes):
            raise WorkflowError(f"Slice has no source diff or contains paths outside its scope: {child.branch}")
        report, _ = task_artifact(child.path, "03-Implementation-Report.md", "implementation-report", child.task_id)
        commands = report["commands"]
        passed = {entry["command"] for entry in commands if entry["status"] == "passed"}
        if (report["plan_digest"] != gate["plan_digest"] or set(option["checks"]) - passed
                or any(entry["status"] == "failed" for entry in commands)
                or report.get("checkout_head") != child.base):
            raise WorkflowError(f"Slice report does not verify the current tip and required checks: {child.branch}")
        if "- [ ]" in child.artifact("TODO.md").read_text(encoding="utf-8"):
            raise WorkflowError(f"Slice checklist has pending items: {child.branch}")
        seen[option["id"]] = {"branch": child.branch, "commit": child.base}
    if expected.keys() != seen.keys():
        raise WorkflowError("Integration needs all approved slices.")
    return seen
