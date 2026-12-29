"""Prepare and validate supervised stages. The operator launches them in T3."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import yaml
from contracts import (
    ROOT, TASK_ID, WorkflowError, check_plan, check_review, load_yaml, markdown, task_artifact, validate,
)
from jsonschema import Draft202012Validator
from yaml import YAMLError
from parallel import bind, dirty_paths, payload, review_heads, slices, verify_assignment
from results import RECEIPT as RESULTS_RECEIPT, REPORT as RESULTS_REPORT, record as record_results, verify as verify_results
from settings import DEFAULT_PROFILE, HOST, load_routing, migrate, permissions, settings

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

    def exclude_run_state(self):
        if git(self.root, "ls-files", "--", ".workflow/"):
            raise WorkflowError("This project already tracks .workflow/; resolve that before running the lab.")
        probe = subprocess.run(
            ["git", "-C", str(self.root), "check-ignore", "-q", "--", ".workflow/runs/.probe"],
            check=False,
        )
        if probe.returncode == 0:
            return
        if probe.returncode != 1:
            raise WorkflowError("Could not check the worktree exclusion.")
        exclude = Path(git(self.root, "rev-parse", "--path-format=absolute", "--git-path",
                           "info/exclude").decode().strip())
        if exclude.is_symlink():
            raise WorkflowError("Refusing to modify a linked Git exclude file.")
        exclude.parent.mkdir(parents=True, exist_ok=True)
        pattern = b"/.workflow/"
        if not exclude.exists() or pattern not in exclude.read_bytes().splitlines():
            with exclude.open("ab") as target:
                target.write(b"\n" + pattern + b"\n")
        git(self.root, "check-ignore", "--", ".workflow/runs/.probe")

    def start(self, args):
        data = {
            "schema_version": "1.0", "task_id": self.task_id, "level": "full",
            "data_profile": args.profile, "title": args.title, "objective": args.objective,
            "constraints": args.constraint, "acceptance_criteria": args.accept,
        }
        self.write_request(data)

    def write_request(self, data):
        validate("task", data)
        self.exclude_run_state()
        self.path.mkdir(parents=True, exist_ok=True)
        request = "---\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True) + "---\n"
        with (self.path / "00-request.md").open("x", encoding="utf-8") as file:
            file.write(request)

    def plan(self):
        self.artifact(PLAN)
        plan = check_plan(self.path, self.task_id)
        if plan.get("blocking_questions", plan["open_questions"]):
            raise WorkflowError("Gate A is blocked by open questions.")
        work_slices = slices(plan)
        if any(item["branch"] == self.branch for item in work_slices):
            raise WorkflowError("The integration branch must be separate from slice branches.")
        request = self.path / "00-request.md"
        if request.exists():
            self.artifact("00-request.md")
            task, _ = task_artifact(self.path, "00-request.md", "task", self.task_id)
            required = set(task.get("implementation_harnesses", ()))
            assigned = {item["harness"] for item in work_slices}
            if required - assigned:
                raise WorkflowError("The plan needs independent implementation slices for " +
                                    ", ".join(sorted(required - assigned)) + ".")
            if required and any(len({step.strip().casefold() for step in item["todo"] if step.strip()}) < 2
                                for item in work_slices):
                raise WorkflowError("Each implementation slice needs at least two distinct milestones.")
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


def remember_model(args):
    if not args.confirm:
        raise WorkflowError("Remember a route only after the developer approves its exact endpoint and profile.")
    visible = json.loads(args.visible_catalog.read_text(encoding="utf-8"))
    if args.model not in visible.get(args.harness, []):
        raise WorkflowError("The approved model must be visible for this harness in T3.")
    path = args.routing or HOST
    if path.is_symlink():
        raise WorkflowError("Refusing to write a linked routing file.")
    if path.suffix.lower() == ".json":
        saved = settings(path) if path.is_file() else migrate()
    else:
        saved = load_yaml(path.read_text(encoding="utf-8")) if path.is_file() else {"version": 1}
    if saved.get("version") != 1:
        raise WorkflowError("Unknown remembered routing configuration version.")
    _, effective = load_routing(args.routing if path.is_file() else None)
    approved = effective.get("profiles", {}).get(args.profile, {}).get(args.harness, [])
    approved = approved if isinstance(approved, list) else [approved]
    saved.setdefault("profiles", {}).setdefault(args.profile, {})[args.harness] = list(
        dict.fromkeys([*(item for item in approved if item), args.model])
    )
    saved.setdefault("defaults", {}).setdefault(args.profile, {})[args.harness] = args.model
    if path.suffix.lower() == ".json":
        atomic_write(path, payload(validate("settings", saved)))
    else:
        atomic_write(path, yaml.safe_dump(saved, sort_keys=False, allow_unicode=True).encode())
    return {"harness": args.harness, "model": args.model, "profile": args.profile}


def choose_route(config_path, role, profile, chosen_harness=None, chosen_model=None):
    catalog, local = load_routing(config_path)
    harness = chosen_harness or local.get("roles", {}).get(role, catalog["roles"][role])
    catalog_model = local.get("models", {}).get(harness, catalog["models"].get(harness))
    allowed = local.get("profiles", {}).get(profile, {}).get(harness)
    allowed = allowed if isinstance(allowed, list) else [allowed]
    if chosen_model is None:
        chosen_model = local.get("defaults", {}).get(profile, {}).get(harness)
    if chosen_model is None and catalog_model in allowed:
        chosen_model = catalog_model
    if chosen_model is not None and chosen_model not in allowed:
        raise WorkflowError(f"Model is not approved for {harness} and profile {profile}.")
    if chosen_model is None and len(allowed) > 1:
        raise WorkflowError(f"Choose one of the approved {harness} models with --model.")
    model = chosen_model or (allowed[0] if allowed else None)
    if not isinstance(model, str) or not model.strip() or any(c.isspace() for c in model):
        hint = f" Saved preference: {catalog_model}." if catalog_model else ""
        raise WorkflowError(f"No approved {harness} model for {profile}.{hint}")
    return harness, model


def configuration(config_path, profile, visible):
    catalog, local = load_routing(config_path)
    roles = {**catalog["roles"], **local.get("roles", {})}
    for harness in sorted(set(roles.values())):
        candidates = visible.get(harness, [])
        preferred = local.get("models", {}).get(harness, catalog["models"].get(harness))
        ranked = sorted(candidates, key=lambda value: bool(preferred and preferred.lower() not in value.lower()))
        try:
            _, selected = choose_route(config_path, "planner", profile, harness)
            status = "configured" if not visible or selected in candidates else "not visible in T3"
        except WorkflowError:
            selected, status = None, "needs approval or default"
        yield {"harness": harness, "status": status, "model": selected,
               "preferred_model": preferred, "observed_candidates": ranked}


def next_model(args, visible):
    _, local = load_routing(args.routing)
    approved = local.get("profiles", {}).get(args.profile, {}).get(args.harness, [])
    approved = approved if isinstance(approved, list) else [approved]
    routes = local.get("fallbacks", {}).get(args.profile, {}).get(args.harness, [])
    available = set(visible.get(args.harness, ())) - set(args.failed)
    for model in routes:
        if model in approved and model in available:
            return {"harness": args.harness, "model": model, "profile": args.profile}
    raise WorkflowError(f"No visible, approved fallback remains for {args.harness} and profile {args.profile}.")


def dispatch_plan(run, routing=None):
    receipt = run.approval("A")
    if run.base != receipt["base_commit"] or run.writer.exists():
        raise WorkflowError("Dispatch from the original idle integration worktree.")
    task, _ = task_artifact(run.path, "00-request.md", "task", run.task_id)
    work = slices(run.plan())
    _, local_config = load_routing(routing)
    required = set(task.get("implementation_harnesses", ("opencode", "pi")))
    if {item["harness"] for item in work} != required:
        raise WorkflowError("Dispatch requires independent slices for the approved implementation harnesses.")
    jobs = []
    for item in work:
        harness, model = choose_route(routing, "implementer", task["data_profile"], item["harness"])
        jobs.append({
            "slice": item["id"], "branch": item["branch"], "harness": harness,
            "model": model, "milestones": item["todo"], "checks": item["checks"],
            "t3": {
                "target": {"driverKind": harness, "model": model},
                "runtimeMode": permissions(local_config, harness)["runtimeMode"], "interactionMode": "default",
                "role": "implementation", "mode": "async",
                "clientRequestId": f"lab-{run.task_id}-{item['id']}-{receipt['plan_digest'][:12]}",
            },
        })
    return {"task_id": run.task_id, "base_commit": run.base, "integration_worktree": str(run.root),
            "permissionMode": permissions(local_config, "codex")["requestedMode"], "jobs": jobs}


def stage_context(run, args):
    role, names = STAGES[args.stage]
    run.artifact("00-request.md")
    task, _ = task_artifact(run.path, "00-request.md", "task", run.task_id)
    profile = task["data_profile"]
    assignment = verify_assignment(run, Run, digest_files, git)
    approved_plan = run.plan() if args.stage != "plan" else {}
    planned_slices = slices(approved_plan)
    review_required = approved_plan.get("live_review", {}).get("enabled", True)
    outcome = verify_results(run, digest_files) if args.stage == "closeout" else None
    incomplete_review = outcome and outcome["review"] in {"blocked", "partial"}
    if args.stage == "review" and not review_required:
        raise WorkflowError("The approved plan explicitly skips Live Review.")
    if assignment and args.stage not in {"implement", "resume"}:
        raise WorkflowError("Run integration, QA and triage from the integration worktree.")
    if planned_slices and args.stage in {"implement", "resume"}:
        raise WorkflowError("Bind and implement each approved slice in its own worktree.")
    selected = args.harness
    if args.stage == "implement" and assignment:
        if selected and selected != assignment["harness"]:
            raise WorkflowError("Use the assigned harness or resume from a recorded handoff.")
        selected = assignment["harness"]
    elif args.stage in {"implement", "fix"} and selected:
        catalog, config = load_routing(args.routing)
        roles = {**catalog["roles"], **config.get("roles", {})}
        if selected not in {roles["implementer"], roles["parallel_implementer"]}:
            raise WorkflowError("Choose a configured implementation harness.")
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
        catalog, config = load_routing(args.routing)
        roles = {**catalog["roles"], **config.get("roles", {})}
        order = list(dict.fromkeys(roles[role] for role in (
            "implementer", "parallel_implementer", "backup_implementer", "planner"
        )))
        sender = handoff.get("from_harness")
        remaining = order[order.index(sender) + 1:] if sender in order else []
        if not remaining and (assignment or sender):
            raise WorkflowError("This handoff has no eligible fallback.")
        eligible = remaining[0] if remaining else roles["backup_implementer"]
        if selected and selected != eligible:
            raise WorkflowError("Requested fallback differs from the handoff route.")
        selected = eligible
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
    if planned_slices and args.stage in {"review", "triage", "fix", "closeout"} and not incomplete_review:
        receipt = integration_receipt(run)
        for tip in receipt["tips"].values():
            git(run.root, "merge-base", "--is-ancestor", tip["commit"], run.base)
        artifacts.append("integration.json")
    if args.stage in {"review", "triage", "closeout"} and not incomplete_review:
        run.artifact("03-Implementation-Report.md")
        report, _ = task_artifact(run.path, "03-Implementation-Report.md", "implementation-report", run.task_id)
        if report["plan_digest"] != run.approval("A")["plan_digest"]:
            raise WorkflowError("Implementation report refers to a different plan.")
        if planned_slices and (dirty_paths(git, run.root, run.base)
                               or report.get("checkout_head") != run.base
                               or not any(c["status"] == "passed" for c in report["commands"])):
            raise WorkflowError("Run integration tests and record results for this exact merged commit.")
        artifacts.append("03-Implementation-Report.md")
    if args.stage in {"triage", "fix"}:
        run.artifact("live-review.json")
        run.artifact("04-Live-Review.md")
        check_review(run.path, run.task_id)
        artifacts.extend(["04-Live-Review.md", "live-review.json"])
    if outcome:
        artifacts.extend([RESULTS_REPORT, RESULTS_RECEIPT])
        artifacts = list(dict.fromkeys([*artifacts, *outcome["inputs"]]))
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
        policy.append("Check the bound worktree and read the touched code as part of implementation. "
                      "Implement and test the approved scope in this run. Update TODO.md and report the exact commit tested.")
        policy.append("Record the last completed milestone, test evidence, next step and blockers in TODO.md "
                      "after each milestone. Reload the approved slice and TODO.md after context compaction.")
    if args.stage == "review":
        policy.append("Read the implementers' unit and integration test results before Live Review. "
                      "Run the approved visual and interaction checks now using the project's test build or local server. "
                      "Attach captures where applicable. Record any unavailable environment and checks attempted.")
    if args.stage == "triage":
        policy.append("After triage, run record-results and link the report in the developer's brief, even for zero findings.")
    if args.stage == "integrate":
        policy.append("Compare the listed tips. The operator authorizes and performs Git merges separately.")
    if outcome:
        policy.append("Link the results report in the user reply. Use its recorded outcome and distinguish "
                      "required corrections or refactors, recommendations and unverified requirements.")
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
    _, config = load_routing(args.routing)
    return {"harness": harness, "model": model, "worktree": str(run.root),
            "permissions": permissions(config, harness), "prompt": prompt}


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


def intake(project, brief, routing=None):
    if not isinstance(brief, dict):
        raise WorkflowError("Expected a task brief object.")
    generated_id = f"LAB-{uuid4().int % (10**12):012d}"
    base_config, local_config = load_routing(routing)
    data = {
        **brief, "schema_version": "1.0", "level": "full",
        "task_id": brief.get("task_id", generated_id),
        "data_profile": brief.get("data_profile", local_config.get("default_profile", DEFAULT_PROFILE)),
        "constraints": brief.get("constraints", []),
        "implementation_harnesses": [
            local_config.get("roles", {}).get(role, base_config["roles"][role])
            for role in ("implementer", "parallel_implementer")
        ],
    }
    validate("task", data)
    run = Run(project.resolve(), data["task_id"])
    choose_route(routing, "planner", data["data_profile"])
    request = run.path / "00-request.md"
    if request.exists():
        run.artifact("00-request.md")
        existing, _ = task_artifact(run.path, "00-request.md", "task", run.task_id)
        if existing != data:
            raise WorkflowError("This task ID already contains a different request.")
    else:
        run.write_request(data)
    args = SimpleNamespace(stage="plan", routing=routing, harness=None, model=None, skill=[], claim=False)
    return {"task_id": run.task_id, "request": str(request), **stage_context(run, args)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("validate-source")
    show = subs.add_parser("show-settings", help="Print the effective lab pipeline and routing.")
    show.add_argument("--routing", type=Path)
    migration = subs.add_parser("migrate-settings", help="Create the consolidated host settings file.")
    migration.add_argument("--apply", action="store_true")
    config = subs.add_parser("configuration", help="Check approvals against an optional observed T3 model catalog.")
    config.add_argument("--routing", type=Path)
    config.add_argument("--profile")
    config.add_argument("--visible-catalog", type=Path, help="JSON mapping of harnesses to model IDs observed in T3.")
    fallback = subs.add_parser("next-model", help="Select a configured fallback after a quota or model availability failure.")
    fallback.add_argument("--routing", type=Path)
    fallback.add_argument("--profile", required=True)
    fallback.add_argument("--harness", choices=("codex", "opencode", "pi"), required=True)
    fallback.add_argument("--failed", action="append", required=True, help="Exact model ID already failed in this recovery. Repeat for each attempt.")
    fallback.add_argument("--visible-catalog", type=Path, required=True)
    remember = subs.add_parser("remember-model", help="Save a developer-approved T3 model for later tasks.")
    remember.add_argument("--profile", required=True)
    remember.add_argument("--harness", choices=("codex", "opencode", "pi"), required=True)
    remember.add_argument("--model", required=True)
    remember.add_argument("--routing", type=Path)
    remember.add_argument("--visible-catalog", type=Path, required=True)
    remember.add_argument("--confirm", action="store_true")
    first_turn = subs.add_parser("intake", help="Read a structured project brief as JSON from stdin.")
    first_turn.add_argument("--project", type=Path, default=Path.cwd())
    first_turn.add_argument("--routing", type=Path)
    for command in ("start", "prepare", "approve", "snapshot", "release", "verify-review", "record-results", "dispatch-plan",
                    "bind-slice", "begin-slice", "check-integration"):
        sub = subs.add_parser(command)
        sub.add_argument("--project", type=Path, default=Path.cwd())
        sub.add_argument("--task", required=True)
        if command == "start":
            sub.add_argument("--title", required=True)
            sub.add_argument("--objective", required=True)
            sub.add_argument("--profile")
            sub.add_argument("--constraint", action="append", default=[])
            sub.add_argument("--accept", action="append", required=True)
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
        if command == "begin-slice":
            sub.add_argument("--integration-project", type=Path, required=True)
            sub.add_argument("--slice", required=True)
            sub.add_argument("--routing", type=Path)
            sub.add_argument("--model")
        if command == "dispatch-plan":
            sub.add_argument("--routing", type=Path)
        if command == "check-integration":
            sub.add_argument("--slice-project", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        if args.command == "validate-source":
            validate_source()
            print("Schemas and skill manifests valid.")
            return 0
        if args.command == "intake":
            print(json.dumps(intake(args.project, json.load(sys.stdin), args.routing), indent=2))
            return 0
        if args.command == "show-settings":
            print(json.dumps(load_routing(args.routing)[1], indent=2))
            return 0
        if args.command == "migrate-settings":
            if HOST.is_symlink():
                raise WorkflowError("Refusing to use a linked host settings file.")
            if HOST.is_file():
                settings(HOST)
                print(f"Settings already consolidated: {HOST}")
            elif args.apply:
                content = payload(migrate())
                with HOST.open("xb") as target:
                    target.write(content)
                print(f"Settings consolidated: {HOST}")
            else:
                print(json.dumps(migrate(), indent=2))
            return 0
        if args.command in {"configuration", "next-model"}:
            visible = json.loads(args.visible_catalog.read_text(encoding="utf-8-sig")) if args.visible_catalog else {}
            if not isinstance(visible, dict) or any(
                not isinstance(models, list) or not all(isinstance(value, str) for value in models)
                for models in visible.values()
            ):
                raise WorkflowError("Expected a JSON mapping of harnesses to lists of model IDs.")
            if args.command == "next-model":
                result = next_model(args, visible)
            else:
                _, config = load_routing(args.routing)
                profile = args.profile or config.get("default_profile", DEFAULT_PROFILE)
                result = list(configuration(args.routing, profile, visible))
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "remember-model":
            print(json.dumps(remember_model(args), indent=2))
            return 0
        run = Run(args.project.resolve(), args.task)
        if args.command == "start":
            if not args.profile:
                args.profile = load_routing(None)[1].get("default_profile", DEFAULT_PROFILE)
            run.start(args)
            print(run.artifact("00-request.md"))
        elif args.command == "prepare":
            if args.stage == "plan":
                run.exclude_run_state()
            context = stage_context(run, args)
            print(f"Harness: {context['harness']} | Model: {context['model']}")
            print(f"T3 permission: {context['permissions']['runtimeMode']}")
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
        elif args.command == "record-results":
            print(json.dumps(record_results(run, json.load(sys.stdin), digest_files, atomic_write), indent=2))
        elif args.command == "dispatch-plan":
            print(json.dumps(dispatch_plan(run, args.routing), indent=2))
        elif args.command == "bind-slice":
            child = Run(args.slice_project, run.task_id)
            print(json.dumps(bind(run, child, args.slice, git, atomic_write, digest_files), indent=2))
        elif args.command == "begin-slice":
            if git(run.root, "rev-parse", "--absolute-git-dir") == git(
                run.root, "rev-parse", "--path-format=absolute", "--git-common-dir"
            ):
                raise WorkflowError("Begin a slice in a linked T3 worktree, not the primary checkout.")
            parent = Run(args.integration_project.resolve(), run.task_id)
            option = next((item for item in slices(parent.plan()) if item["id"] == args.slice), None)
            if not option:
                raise WorkflowError("Slice is absent from the approved plan.")
            parent.approval("A")
            task, _ = task_artifact(parent.path, "00-request.md", "task", run.task_id)
            if task.get("implementation_harnesses"):
                launch = dispatch_plan(parent, args.routing)
                job = next(entry for entry in launch["jobs"] if entry["slice"] == args.slice)
                if args.model and args.model != job["model"]:
                    raise WorkflowError("The requested model differs from the dispatch plan.")
                args.model = job["model"]
            choose_route(args.routing, "implementer", task["data_profile"], option["harness"], args.model)
            existing = verify_assignment(run, Run, digest_files, git)
            if existing:
                record = json.loads(run.artifact("assignment.json").read_text(encoding="utf-8"))
                if existing != option or Path(record["parent_worktree"]).resolve() != parent.root:
                    raise WorkflowError("This worktree belongs to another assignment.")
            else:
                bind(parent, run, args.slice, git, atomic_write, digest_files, adopt_branch=True)
            args.stage, args.harness, args.skill, args.claim = "implement", None, [], True
            print(json.dumps(stage_context(run, args), indent=2))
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
