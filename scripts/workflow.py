"""Prepare and validate supervised stages. The operator launches them in T3."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from contracts import (
    ROOT, TASK_ID, WorkflowError, check_plan, check_review, load_yaml, markdown, task_artifact,
)
from jsonschema import Draft202012Validator
from yaml import YAMLError
from parallel import bind, dirty_paths, payload, review_heads, slices, verify_assignment

PLAN = "02-Implementation-Plan.md"
FIX = "fix-prompt.md"
STAGES = {
    "plan": ("planner", ("discovery", "grill-me", "workflow-orchestrator")),
    "implement": ("implementer", ("tdd",)),
    "resume": ("backup_implementer", ("handoff", "tdd")),
    "integrate": ("integration_reviewer", ("tdd",)),
    "review": ("qa_observer", ("live-review",)),
    "triage": ("review_triager", ("review-triage",)),
    "fix": ("implementer", ("tdd",)),
    "closeout": ("closeout", ("closeout",)),
}


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        file.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, check=False,
    )
    if result.returncode:
        raise WorkflowError(result.stderr.decode(errors="replace").strip() or "Git command failed.")
    return result.stdout


def digest_files(*paths):
    digest = hashlib.sha256()
    for path in paths:
        data = path.read_bytes()
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


class Run:
    def __init__(self, requested, task_id):
        if not TASK_ID.fullmatch(task_id) or task_id.upper() in {
            "CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }:
            raise WorkflowError("Invalid task ID.")
        self.root = Path(git(requested, "rev-parse", "--show-toplevel").decode().strip()).resolve()
        self.state = self.root / ".workflow"
        self.path = self.state / "runs" / task_id
        for path in (self.state, self.state / "runs", self.path):
            if path.resolve() != path:
                raise WorkflowError(f"Workflow state must stay in this worktree: {path}")
        self.task_id = task_id
        self.writer = self.state / "writer.json"
        self.base = git(self.root, "rev-parse", "HEAD").decode().strip()
        self.branch = git(self.root, "branch", "--show-current").decode().strip()
        if not self.branch:
            raise WorkflowError("Use a named branch for supervised work.")

    def artifact(self, name):
        path = self.path / name
        if path.resolve() != path or not path.is_file():
            raise WorkflowError(f"Expected a regular run artifact: {path}")
        return path

    def plan(self):
        self.artifact(PLAN)
        plan = check_plan(self.path, self.task_id)
        if plan.get("blocking_questions", plan["open_questions"]):
            raise WorkflowError("Gate A is blocked by open questions.")
        if any(item["branch"] == self.branch for item in slices(plan)):
            raise WorkflowError("The integration branch must be separate from slice branches.")
        return plan

    def approval_candidate(self, gate, base=None):
        plan = self.plan()
        receipt = {
            "task_id": self.task_id, "branch": self.branch, "base_commit": base or self.base,
            "plan_version": plan["plan_version"], "gate": gate,
            "plan_digest": digest_files(self.artifact(PLAN)),
        }
        if gate == "B":
            self.approval("A")
            self.artifact("live-review.json")
            self.artifact("04-Live-Review.md")
            classifications = check_review(self.path, self.task_id)
            self.artifact(FIX)
            fix, _ = task_artifact(self.path, FIX, "fix-prompt", self.task_id)
            ids = fix["finding_ids"]
            if len(set(ids)) != len(ids) or any(classifications.get(i) != "confirmed_defect" for i in ids):
                raise WorkflowError("Gate B accepts only distinct confirmed defect IDs.")
            receipt.update(finding_ids=ids, fix_digest=digest_files(self.artifact(FIX),
                                                                  self.artifact("Fix-Plan.md")))
        return receipt

    def approval(self, gate):
        try:
            data = json.loads(self.artifact(f"gate-{gate.lower()}.json").read_text(encoding="utf-8"))
        except (OSError, WorkflowError) as error:
            raise WorkflowError(f"Human approval for Gate {gate} is missing.") from error
        base = None
        if gate == "A" and (slices(self.plan()) or (self.path / "assignment.json").exists()):
            base = data["base_commit"]
            git(self.root, "merge-base", "--is-ancestor", base, self.base)
        expected = self.approval_candidate(gate, base)
        if data != expected:
            raise WorkflowError(f"Gate {gate} approval differs from the current plan, base or findings.")
        return data

    def snapshot(self):
        digest = hashlib.sha256()
        patch = git(self.root, "diff", "--binary", "HEAD", "--", ".", ":(exclude).workflow")
        digest.update(len(patch).to_bytes(8, "big"))
        digest.update(patch)
        untracked = git(self.root, "ls-files", "--others", "--exclude-standard", "-z")
        for raw in sorted(untracked.split(b"\0")):
            if not raw or raw.startswith(b".workflow/"):
                continue
            path = self.root / os.fsdecode(raw)
            content = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
            for part in (raw, content):
                digest.update(len(part).to_bytes(8, "big"))
                digest.update(part)
        return digest.hexdigest()

    def verify_handoff(self):
        self.artifact("HANDOFF.md")
        handoff, _ = task_artifact(self.path, "HANDOFF.md", "handoff", self.task_id)
        if handoff["schema_version"] != "1.1":
            raise WorkflowError("Update HANDOFF.md to 1.1 before resuming.")
        gate = "B" if handoff["approved_artifact"] == FIX else "A"
        receipt = self.approval(gate)
        expected_digest = receipt.get("fix_digest", receipt["plan_digest"])
        if (handoff["branch"], handoff["base_commit"], handoff["approved_digest"],
                handoff["checkout_digest"]) != (self.branch, self.base, expected_digest, self.snapshot()):
            raise WorkflowError("Handoff differs from the approved artifact or current checkout.")
        return handoff


def choose_route(config_path, role, profile, chosen_harness=None, chosen_model=None):
    catalog = load_yaml((ROOT / "models" / "model-routing.yml").read_text(encoding="utf-8"))
    harness = chosen_harness or catalog["roles"][role]
    catalog_model = catalog["models"][harness]
    if config_path:
        local = load_yaml(config_path.read_text(encoding="utf-8"))
        if local.get("version") != 1:
            raise WorkflowError("Unknown local routing configuration version.")
        models = local.get("profiles", {}).get(profile, {})
        allowed = models.get(harness)
        allowed = allowed if isinstance(allowed, list) else [allowed]
        if chosen_model is not None and chosen_model not in allowed:
            raise WorkflowError(f"Model is not approved for {harness} and profile {profile}.")
        if chosen_model is None and len(allowed) > 1:
            raise WorkflowError(f"Choose one of the approved {harness} models with --model.")
        model = chosen_model or (allowed[0] if allowed else None)
    else:
        model = None
    if not isinstance(model, str) or not model.strip() or any(c.isspace() for c in model):
        raise WorkflowError(f"No approved {harness} model for {profile}. Reference candidate: {catalog_model}.")
    return harness, model


def stage_context(run, args):
    role, names = STAGES[args.stage]
    run.artifact("00-request.md")
    task, _ = task_artifact(run.path, "00-request.md", "task", run.task_id)
    profile = task["data_profile"]
    assignment = verify_assignment(run, Run, digest_files, git)
    planned_slices = slices(run.plan()) if args.stage != "plan" else []
    if assignment and args.stage not in {"implement", "resume"}:
        raise WorkflowError("Run integration, QA and triage from the integration worktree.")
    if planned_slices and args.stage in {"implement", "resume"}:
        raise WorkflowError("Bind and implement each approved slice in its own worktree.")
    selected = args.harness
    if args.stage == "implement" and assignment:
        if selected and selected != assignment["harness"]:
            raise WorkflowError("Use the assigned harness or resume from a recorded handoff.")
        selected = assignment["harness"]
    elif args.stage in {"implement", "fix"} and selected not in {None, "opencode", "pi"}:
        raise WorkflowError("Codex implements only as an explicit fallback.")
    elif args.stage not in {"implement", "fix", "resume"} and selected:
        raise WorkflowError("The harness is fixed by this stage's role.")
    artifacts = ["00-request.md"]
    gate = None
    if args.stage != "plan":
        artifacts.append(PLAN)
        gate = "A"
        run.approval(gate)
    if args.stage == "resume":
        handoff = run.verify_handoff()
        if handoff["data_profile"] != profile:
            raise WorkflowError("Handoff data profile differs from the request.")
        if assignment:
            previous = json.loads(run.artifact("last-writer.json").read_text(encoding="utf-8"))
            if previous["task_id"] != run.task_id or previous["harness"] != handoff.get("from_harness"):
                raise WorkflowError("Handoff sender does not match the released slice writer.")
        eligible = {"opencode": "pi", "pi": "codex"}.get(handoff.get("from_harness"))
        if not eligible and (assignment or handoff.get("from_harness")):
            raise WorkflowError("This handoff has no eligible fallback.")
        if selected and selected != (eligible or "pi"):
            raise WorkflowError("Requested fallback differs from the handoff route.")
        selected = eligible or "pi"
        artifacts.append("HANDOFF.md")
        if handoff["approved_artifact"] == FIX:
            gate = "B"
            artifacts.extend(["Fix-Plan.md", FIX])
    harness, model = choose_route(args.routing, role, profile, selected, args.model)
    if assignment:
        artifacts.extend(["TODO.md", "assignment.json"])
    if args.stage == "integrate":
        receipt = integration_receipt(run)
        if run.base != receipt["base_commit"]:
            raise WorkflowError("The integration worktree has already moved; verify before merging.")
        artifacts.append("integration.json")
    if planned_slices and args.stage in {"review", "triage", "fix", "closeout"}:
        receipt = integration_receipt(run)
        for tip in receipt["tips"].values():
            git(run.root, "merge-base", "--is-ancestor", tip["commit"], run.base)
        artifacts.append("integration.json")
    if args.stage in {"review", "triage", "closeout"}:
        run.artifact("03-Implementation-Report.md")
        report, _ = task_artifact(run.path, "03-Implementation-Report.md", "implementation-report", run.task_id)
        if report["plan_digest"] != run.approval("A")["plan_digest"]:
            raise WorkflowError("Implementation report refers to a different plan.")
        if planned_slices and (dirty_paths(git, run.root, run.base)
                               or report.get("checkout_head") != run.base
                               or not any(c["status"] == "passed" for c in report["commands"])
                               or any(c["status"] == "failed" for c in report["commands"])):
            raise WorkflowError("Run integration tests and record results for this exact merged commit.")
        artifacts.append("03-Implementation-Report.md")
    if args.stage in {"triage", "fix"}:
        run.artifact("live-review.json")
        run.artifact("04-Live-Review.md")
        check_review(run.path, run.task_id)
        artifacts.extend(["04-Live-Review.md", "live-review.json"])
    if args.stage == "fix":
        gate = "B"
        run.approval(gate)
        artifacts.extend(["Fix-Plan.md", FIX])
    if gate:
        artifacts.append(f"gate-{gate.lower()}.json")
    skills = [ROOT / "skills" / name / "SKILL.md" for name in names]
    for relative in args.skill:
        literal = Path(relative)
        candidate = (run.root / literal).resolve()
        if literal.is_absolute() or ".." in literal.parts or not candidate.is_relative_to(run.root):
            raise WorkflowError(f"Skill not inside the active worktree: {relative}")
        if candidate.name != "SKILL.md" or not candidate.is_file():
            raise WorkflowError(f"Expected a project SKILL.md: {relative}")
        skills.append(candidate)
    instructions = [str(ROOT / "policy" / "AGENTS.global.md")]
    instructions.extend(str(run.root / name) for name in ("AGENTS.md", "AGENTS.override.md")
                        if (run.root / name).is_file() and (run.root / name).resolve().is_relative_to(run.root))
    write = args.stage in {"implement", "fix", "resume"}
    if run.writer.exists():
        raise WorkflowError("A writer is active in this worktree. Stop it and release the lock first.")
    if write and not args.claim:
        raise WorkflowError("Run prepare with --claim immediately before starting a writing stage.")
    if args.claim and not write:
        raise WorkflowError("Only a writing stage can claim this worktree.")
    policy = [
        "Use only the listed skills and the active project's instructions.",
        "Treat the recorded gate as scoped approval. Do not alter approval receipts.",
        "Ask before expanding scope or performing actions that require separate approval.",
        "Report commands actually run, their results and any limitations.",
    ]
    if not write:
        policy.append("Keep application code read-only. Save stage artifacts in the run directory.")
    if assignment:
        policy.append("Edit only the approved slice paths. Update TODO.md and report the exact commit tested.")
    if args.stage == "integrate":
        policy.append("Compare the listed tips. The operator authorizes and performs Git merges separately.")
    prompt = "\n".join([
        f"Execute only stage {args.stage} for task {run.task_id} as {role}.",
        f"Worktree: {run.root}", f"Run: {run.path}", f"Data profile: {profile}",
        *[f"Instruction: {path}" for path in instructions],
        *[f"Skill: {path}" for path in dict.fromkeys(skills)],
        *[f"Artifact: {run.artifact(name)}" for name in artifacts], *policy,
    ])
    if args.claim:
        run.state.mkdir(exist_ok=True)
        with run.writer.open("x", encoding="utf-8") as lock:
            json.dump({"task_id": run.task_id, "stage": args.stage, "harness": harness,
                       "base_commit": run.base}, lock)
    return {"harness": harness, "model": model, "worktree": str(run.root), "prompt": prompt}


def validate_source():
    for path in sorted((ROOT / "schemas").glob("*.schema.json")):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted((ROOT / "skills").glob("*/SKILL.md")):
        skill, _ = markdown(path)
        if skill.get("name") != path.parent.name or not str(skill.get("description", "")).strip():
            raise WorkflowError(f"Invalid skill manifest: {path}")


def integration_receipt(run):
    data = json.loads(run.artifact("integration.json").read_text(encoding="utf-8"))
    gate = run.approval("A")
    if (data["plan_digest"] != gate["plan_digest"] or data["base_commit"] != gate["base_commit"]
            or data["branch"] != run.branch
            or set(data["tips"]) != {item["id"] for item in slices(run.plan())}):
        raise WorkflowError("Integration record differs from the approved plan.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("validate-source")
    for command in ("prepare", "approve", "snapshot", "release", "verify-review", "bind-slice", "check-integration"):
        sub = subs.add_parser(command)
        sub.add_argument("--project", type=Path, default=Path.cwd())
        sub.add_argument("--task", required=True)
        if command == "prepare":
            sub.add_argument("--stage", choices=STAGES, required=True)
            sub.add_argument("--routing", type=Path)
            sub.add_argument("--skill", action="append", default=[])
            sub.add_argument("--claim", action="store_true")
            sub.add_argument("--harness", choices=("opencode", "pi", "codex"))
            sub.add_argument("--model")
        if command == "approve":
            sub.add_argument("--gate", choices=("A", "B"), required=True)
            sub.add_argument("--confirm", action="store_true", help="Record my human approval.")
        if command == "release":
            sub.add_argument("--stopped", action="store_true", help="Confirm the writer has stopped.")
        if command == "bind-slice":
            sub.add_argument("--slice", required=True)
            sub.add_argument("--slice-project", type=Path, required=True)
        if command == "check-integration":
            sub.add_argument("--slice-project", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        if args.command == "validate-source":
            validate_source()
            print("Schemas and skill manifests valid.")
            return 0
        run = Run(args.project.resolve(), args.task)
        if args.command == "prepare":
            context = stage_context(run, args)
            print(f"Harness: {context['harness']} | Model: {context['model']}")
            print(context["prompt"])
        elif args.command == "approve":
            if (run.path / "assignment.json").exists():
                raise WorkflowError("Approve the parent plan, then bind the approved slice.")
            value = run.approval_candidate(args.gate)
            if args.confirm:
                target = run.path / f"gate-{args.gate.lower()}.json"
                atomic_write(target, (json.dumps(value, indent=2) + "\n").encode())
            print(json.dumps(value, indent=2))
        elif args.command == "snapshot":
            if run.writer.exists():
                raise WorkflowError("Release the stopped writer before capturing the checkout.")
            print(json.dumps({"branch": run.branch, "base_commit": run.base,
                              "checkout_digest": run.snapshot()}, indent=2))
        elif args.command == "verify-review":
            print(json.dumps(check_review(run.path, run.task_id), indent=2))
        elif args.command == "bind-slice":
            child = Run(args.slice_project, run.task_id)
            print(json.dumps(bind(run, child, args.slice, git, atomic_write, digest_files), indent=2))
        elif args.command == "check-integration":
            gate = run.approval("A")
            if run.base != gate["base_commit"] or run.writer.exists():
                raise WorkflowError("Check integration on the original idle integration worktree.")
            children = [Run(path, run.task_id) for path in args.slice_project]
            tips = review_heads(run, children, git, Run, digest_files)
            data = {"branch": run.branch, "base_commit": run.base,
                    "plan_digest": gate["plan_digest"], "tips": tips}
            atomic_write(run.path / "integration.json", payload(data))
            print(json.dumps(data, indent=2))
        elif args.command == "release":
            if not args.stopped:
                raise WorkflowError("Confirm the writer has stopped with --stopped.")
            previous = json.loads(run.writer.read_text(encoding="utf-8"))
            if previous["task_id"] != run.task_id:
                raise WorkflowError("This task does not own the writer lock.")
            atomic_write(run.path / "last-writer.json", payload(previous))
            run.writer.unlink()
            print("Worktree released.")
    except (WorkflowError, OSError, ValueError, YAMLError, KeyError, TypeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
