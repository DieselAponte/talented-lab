import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "workflow.py"


def cli(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)], text=True,
                          encoding="utf-8", capture_output=True, check=False)


def artifact(path, data, body=""):
    path.write_text("---\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
                    + "---\n\n" + body, encoding="utf-8")


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.route = self.base / "models.yml"
        self.route.write_text("version: 1\nprofiles:\n  personal:\n"
                              "    codex: fixture-codex\n    opencode: fixture-opencode\n"
                              "    pi: fixture-pi\n", encoding="utf-8")
        self.project = self.new_project("project-a")
        self.run = self.project / ".workflow" / "runs" / "TEST-001"

    def new_project(self, name):
        root = self.base / name
        root.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
        source = root / "app.txt"
        source.write_text("original\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(root), "add", "app.txt"], check=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture",
                        "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"], check=True)
        run = root / ".workflow" / "runs" / "TEST-001"
        run.mkdir(parents=True)
        artifact(run / "00-request.md", {
            "schema_version": "1.0", "task_id": "TEST-001", "title": "Fixture",
            "level": "full", "data_profile": "personal", "objective": "Test workflow",
            "constraints": [], "acceptance_criteria": ["Can reproduce the workflow"],
        })
        self.plan(run, [])
        return root

    def plan(self, run, blocks, slices=None):
        template = (ROOT / "templates/project-workflow/02-Implementation-Plan.md").read_text(encoding="utf-8")
        _, metadata, body = template.split("---", 2)
        data = yaml.safe_load(metadata)
        data.update(task_id="TEST-001", blocking_questions=blocks, open_questions=["informational"])
        if slices:
            data["work_slices"] = slices
        artifact(run / "02-Implementation-Plan.md", data, body)

    def invoke(self, command, *args, project=None, success=True):
        result = cli(CLI, command, "--project", project or self.project, "--task", "TEST-001", *args)
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        return result

    def prepare(self, stage, *args, project=None, success=True):
        return self.invoke("prepare", "--stage", stage, "--routing", self.route, *args,
                           project=project, success=success)

    def test_launcher_accepts_existing_pointer_with_older_description(self):
        root = self.base / "skills"
        args = (ROOT / "scripts" / "setup_t3.py", "--skills-root", root, "--profile", "personal")
        result = cli(*args, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        launcher = root / "talented-lab" / "SKILL.md"
        text = launcher.read_text(encoding="utf-8")
        launcher.write_bytes(re.sub(r"^description: .*", "description: Previous release", text, flags=re.M).encode())
        result = cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Already registered", result.stdout)
        launcher.write_bytes(launcher.read_bytes() + b"Custom instructions\n")
        self.assertEqual(cli(*args).returncode, 1)

    def test_dispatch_uses_implementation_pair_from_approved_task(self):
        request = self.run / "00-request.md"
        _, metadata, body = request.read_text(encoding="utf-8").split("---", 2)
        artifact(request, {**yaml.safe_load(metadata), "implementation_harnesses": ["pi", "codex"]}, body)
        self.plan(self.run, [], [
            {"id": "first", "harness": "pi", "branch": "feat/first", "paths": ["first.txt"],
             "todo": ["First change", "Check input"], "checks": ["First test"]},
            {"id": "second", "harness": "codex", "branch": "feat/second", "paths": ["second.txt"],
             "todo": ["Second change", "Check output"], "checks": ["Second test"]},
        ])
        self.invoke("approve", "--gate", "A", "--confirm")
        jobs = json.loads(self.invoke("dispatch-plan", "--routing", self.route).stdout)["jobs"]
        self.assertEqual([job["harness"] for job in jobs], ["pi", "codex"])

    def test_fallbacks_skip_failed_unapproved_and_invisible_models(self):
        routing = self.base / "settings.json"
        config = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
        config["profiles"]["personal"]["pi"] = ["primary", "invisible", "second", "third"]
        config["fallbacks"] = {"personal": {"pi": ["unapproved", "invisible", "second", "third"]}}
        routing.write_text(json.dumps(config), encoding="utf-8")
        catalog = self.base / "catalog.json"
        catalog.write_text(json.dumps({"pi": ["primary", "unapproved", "second", "third"]}), encoding="utf-8")
        args = ("next-model", "--routing", routing, "--harness", "pi", "--visible-catalog", catalog,
                "--failed", "primary")
        result = cli(CLI, *args, "--profile", "personal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["model"], "second")
        result = cli(CLI, *args, "--profile", "personal", "--failed", "second")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["model"], "third")
        self.assertEqual(cli(CLI, *args, "--profile", "personal", "--failed", "second", "--failed", "third").returncode, 1)
        self.assertEqual(cli(CLI, *args, "--profile", "work").returncode, 1)

    def test_gate_rejects_blocking_questions_and_changed_plan(self):
        self.plan(self.run, ["Which architecture?"])
        self.assertIn("open questions", self.invoke("approve", "--gate", "A", "--confirm", success=False).stderr)
        self.plan(self.run, [])
        self.prepare("implement", "--claim", success=False)
        self.invoke("approve", "--gate", "A", "--confirm")
        path = self.run / "02-Implementation-Plan.md"
        path.write_bytes(path.read_bytes() + b"\nChange after approval.\n")
        self.assertIn("differs", self.prepare("implement", "--claim", success=False).stderr)

    def test_project_skill_isolation_and_default_deny(self):
        other = self.new_project("project-b")
        for root in (self.project, other):
            skill = root / "local" / root.name / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("Local fixture", encoding="utf-8")
        for root in (self.project, other):
            chosen = f"local/{root.name}/SKILL.md"
            prompt = self.prepare("plan", "--skill", chosen, project=root).stdout
            self.assertIn(str(root / chosen), prompt)
            self.assertNotIn(str(other if root == self.project else self.project), prompt)
        self.prepare("plan", "--skill", "../project-b/local/project-b/SKILL.md", success=False)
        unconfigured = self.base / "unconfigured.yml"
        unconfigured.write_text("version: 1\nprofiles: {}\n", encoding="utf-8")
        self.invoke("prepare", "--stage", "plan", "--routing", unconfigured, success=False)

    def test_writer_and_handoff(self):
        gate = json.loads(self.invoke("approve", "--gate", "A", "--confirm").stdout)
        self.prepare("implement", "--claim")
        self.prepare("implement", "--claim", success=False)
        self.prepare("review", success=False)
        self.assertIn("Confirm", self.invoke("release", success=False).stderr)
        self.invoke("release", "--stopped")
        (self.project / "app.txt").write_text("changed\n", encoding="utf-8")
        snapshot = json.loads(self.invoke("snapshot").stdout)
        artifact(self.run / "HANDOFF.md", {
            **snapshot, "schema_version": "1.1", "task_id": "TEST-001",
            "approved_artifact": "02-Implementation-Plan.md", "approved_digest": gate["plan_digest"],
            "level": "full", "data_profile": "personal", "role": "implementer",
            "stage": "implement", "approvals": ["gate-a.json"], "worktree": str(self.project),
            "changed_files": ["app.txt"], "pending": ["finish"], "next_action": "finish",
            "test_results": ["Not run yet"],
        })
        (self.project / "untracked.txt").write_text("invalidates handoff", encoding="utf-8")
        self.assertIn("differs", self.prepare("resume", "--claim", success=False).stderr)
        (self.project / "untracked.txt").unlink()
        self.assertIn("Harness: pi", self.prepare("resume", "--claim").stdout)
        self.invoke("release", "--stopped")

    def test_review_and_gate_b(self):
        approval = json.loads(self.invoke("approve", "--gate", "A", "--confirm").stdout)
        artifact(self.run / "03-Implementation-Report.md", {
            "schema_version": "1.0", "task_id": "TEST-001", "plan_digest": approval["plan_digest"],
            "commands": [{"command": "fixture", "cwd": ".", "status": "skipped",
                          "exit_code": None, "result": "No application fixture needed"}],
        })
        self.assertIn("Harness: codex", self.prepare("review").stdout)
        self.prepare("closeout", success=False)
        finding = {
            "finding_id": "LR-001", "classification": "confirmed_defect", "severity": "low",
            "confidence": 1, "title": "Fixture", "expected": "A", "actual": "B",
            "reproduction_steps": ["Open fixture"], "environment": {
                "build": "test", "url": "http://localhost", "viewport": "1440x900"},
            "evidence": ["evidence/LR-001.txt"], "approval_status": "not_requested",
        }
        report = self.run / "live-review.json"
        report.write_text(json.dumps({"schema_version": "1.0", "task_id": "TEST-001",
                                      "findings": [finding, finding]}), encoding="utf-8")
        (self.run / "04-Live-Review.md").write_text("## Environment\n## Flows covered\n"
                                                   "## Findings\nLR-001\n## Not tested\n", encoding="utf-8")
        self.assertIn("Duplicate", self.invoke("verify-review", success=False).stderr)
        report.write_text(json.dumps({"schema_version": "1.0", "task_id": "TEST-001",
                                      "findings": [finding]}), encoding="utf-8")
        self.assertIn("missing evidence", self.invoke("verify-review", success=False).stderr)
        evidence = self.run / "evidence"
        evidence.mkdir()
        (evidence / "LR-001.txt").write_text("Synthetic evidence", encoding="utf-8")
        self.invoke("verify-review")
        self.assertIn("Harness: codex", self.prepare("triage").stdout)
        (self.run / "Fix-Plan.md").write_text("Correct LR-001", encoding="utf-8")
        data = {"schema_version": "1.0", "task_id": "TEST-001", "gate_b": "pending",
                "finding_ids": ["LR-002"], "scope": ["fixture"], "exclusions": [],
                "files": ["app.txt"], "tests": ["fixture"], "expected_results": ["A"]}
        artifact(self.run / "fix-prompt.md", data)
        self.invoke("approve", "--gate", "B", "--confirm", success=False)
        artifact(self.run / "fix-prompt.md", {**data, "finding_ids": ["LR-001"]})
        self.invoke("approve", "--gate", "B", "--confirm")
        self.assertIn("Harness: opencode", self.prepare("fix", "--claim").stdout)
        self.invoke("release", "--stopped")
        recommendation = {**finding, "finding_id": "LR-002", "classification": "recommendation",
                          "recommended_action": "Add a keyboard shortcut"}
        report.write_text(json.dumps({"schema_version": "1.0", "task_id": "TEST-001",
                                      "findings": [finding, recommendation]}), encoding="utf-8")
        with (self.run / "04-Live-Review.md").open("a", encoding="utf-8") as review:
            review.write("\nLR-002\n")
        result = self.record_result(
            "completed", refactors={"LR-001": "Separate rendering from state updates."},
        )
        outcome = json.loads(result.stdout)
        self.assertEqual(outcome["outcome"], "corrections_required")
        self.assertEqual(outcome["required_refactors"], ["LR-001"])
        self.assertIn("Add a keyboard shortcut", Path(outcome["report"]).read_text(encoding="utf-8"))
        self.assertIn("Harness: codex", self.prepare("closeout").stdout)

    def record_result(self, review, **overrides):
        data = {"review": review, "criteria": [
            {"number": 1, "status": "verified", "evidence": "Fixture test and review trace."},
        ], **overrides}
        return subprocess.run([sys.executable, str(CLI), "record-results", "--project", str(self.project),
                               "--task", "TEST-001"], input=json.dumps(data), text=True,
                              encoding="utf-8", capture_output=True, check=False)

    def test_results_visible_when_review_blocks_or_has_zero_findings(self):
        approval = json.loads(self.invoke("approve", "--gate", "A", "--confirm").stdout)
        result = self.record_result("blocked", gap="Preview could not start.")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["outcome"], "verification_pending")
        report = Path(payload["report"])
        self.assertIn("Preview could not start.", report.read_text(encoding="utf-8"))
        self.assertIn("Results-and-Recommendations.md", self.prepare("closeout").stdout)
        artifact(self.run / "03-Implementation-Report.md", {
            "schema_version": "1.0", "task_id": "TEST-001",
            "plan_digest": approval["plan_digest"], "commands": [],
        })
        (self.run / "04-Live-Review.md").write_text("## Environment\n## Flows covered\n"
                                                   "## Findings\n## Not tested\n", encoding="utf-8")
        (self.run / "live-review.json").write_text(json.dumps(
            {"schema_version": "1.0", "task_id": "TEST-001", "findings": []}), encoding="utf-8")
        self.assertIn("stale", self.prepare("closeout", success=False).stderr)
        result = self.record_result("completed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "verified")
        self.assertIn("Results-and-Recommendations.md", self.prepare("closeout").stdout)
        result = self.record_result("completed", criteria=[])
        self.assertIn("each approved criterion", result.stderr)

    def git(self, path, *args):
        result = subprocess.run(
            ["git", "-C", str(path), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.invalid", *args],
            text=True, capture_output=True, check=True)
        return result.stdout.strip()

    def test_start_bootstraps_local_run_and_excludes_worktrees(self):
        options = ("start", "--project", self.project, "--task", "NEW-001",
                   "--title", "Dashboard", "--objective", "Display totals",
                   "--accept", "Totals match fixture")
        started = cli(CLI, *options)
        self.assertEqual(started.returncode, 0, started.stderr)
        request = self.project / ".workflow/runs/NEW-001/00-request.md"
        self.assertIn("data_profile: personal", request.read_text(encoding="utf-8"))
        child = self.base / "shared-exclude"
        self.git(self.project, "worktree", "add", "-b", "feat/exclude", str(child))
        self.assertEqual(self.git(child, "check-ignore", ".workflow/runs/NEW-001/00-request.md"),
                         ".workflow/runs/NEW-001/00-request.md")
        self.assertFalse((self.project / ".gitignore").exists())
        self.assertEqual(cli(CLI, *options).returncode, 1)

    def test_intake_prepares_context_and_preserves_existing_request(self):
        brief = {
            "task_id": "FIRST-001", "title": "Dashboard", "objective": "Show quarterly sales",
            "data_profile": "personal", "acceptance_criteria": ["Totals match the fixture"],
        }
        command = [sys.executable, str(CLI), "intake", "--project", str(self.project),
                   "--routing", str(self.route)]

        def send(data):
            return subprocess.run(command, input=json.dumps(data), capture_output=True,
                                  text=True, encoding="utf-8", check=False)

        initial = send(brief)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        result = json.loads(initial.stdout)
        self.assertEqual(result["harness"], "codex")
        self.assertIn("Skill:", result["prompt"])
        request = Path(result["request"])
        original = request.read_bytes()
        self.assertEqual(send(brief).returncode, 0)
        self.assertEqual(send({**brief, "objective": "Overwrite the brief"}).returncode, 1)
        self.assertEqual(request.read_bytes(), original)

    def test_launcher_registration_is_explicit_and_preserves_local_changes(self):
        root = self.base / "codex-skills"
        installer = ROOT / "scripts" / "setup_t3.py"
        self.assertEqual(cli(installer, "--skills-root", root).returncode, 0)
        self.assertFalse(root.exists())
        result = cli(installer, "--skills-root", root, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = root / "talented-lab" / "agents" / "openai.yaml"
        policy = yaml.safe_load(config.read_text(encoding="utf-8"))["policy"]
        self.assertFalse(policy["allow_implicit_invocation"])
        self.assertIn("Already registered", cli(installer, "--skills-root", root, "--apply").stdout)
        config.write_text("local edit", encoding="utf-8")
        self.assertEqual(cli(installer, "--skills-root", root, "--apply").returncode, 1)
        self.assertEqual(config.read_text(encoding="utf-8"), "local edit")

    def test_preflight_reports_observed_candidates_and_uses_approved_default(self):
        catalog = self.base / "catalog.json"
        catalog.write_text(json.dumps({"opencode": ["fixture-opencode"], "pi": ["fixture-pi"]}), encoding="utf-8")
        self.route.write_text("version: 1\nprofiles:\n  personal:\n"
                              "    opencode: [other, fixture-opencode]\n"
                              "defaults:\n  personal:\n    opencode: fixture-opencode\n", encoding="utf-8")
        result = cli(CLI, "configuration", "--profile", "personal", "--routing", self.route,
                     "--visible-catalog", catalog)
        self.assertEqual(result.returncode, 0, result.stderr)
        status = {item["harness"]: item for item in json.loads(result.stdout)}
        self.assertEqual(status["opencode"]["model"], "fixture-opencode")
        self.assertEqual(status["opencode"]["status"], "configured")
        self.assertEqual(status["pi"]["observed_candidates"], ["fixture-pi"])
        self.assertIsNone(status["pi"]["model"])

    def test_remember_model_reuses_exact_approval_in_the_selected_profile(self):
        catalog = self.base / "visible.json"
        catalog.write_text(json.dumps({"pi": ["fixture-pi-work"]}), encoding="utf-8")
        args = ("remember-model", "--profile", "work", "--harness", "pi", "--model",
                "fixture-pi-work", "--visible-catalog", catalog, "--routing", self.route)
        self.assertNotEqual(cli(CLI, *args).returncode, 0)
        result = cli(CLI, *args, "--confirm")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = yaml.safe_load(self.route.read_text(encoding="utf-8"))
        self.assertEqual(config["defaults"]["work"]["pi"], "fixture-pi-work")
        self.assertEqual(config["profiles"]["personal"]["pi"], "fixture-pi")

    def test_named_profiles_and_supervised_mode_from_one_settings_file(self):
        path = self.base / "settings.json"
        config = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
        config["permissions"]["mode"] = "supervised"
        config["profiles"]["client-a"] = {"codex": "fixture-codex"}
        config["default_profile"] = "client-a"
        path.write_text(json.dumps(config), encoding="utf-8")
        command = [sys.executable, str(CLI), "intake", "--project", str(self.project), "--routing", str(path)]
        result = subprocess.run(command, input=json.dumps({
            "title": "Private interface", "objective": "Keep a behavior",
            "acceptance_criteria": ["Fixture is unchanged"],
        }), text=True, encoding="utf-8", capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        context = json.loads(result.stdout)
        self.assertEqual(context["model"], "fixture-codex")
        self.assertEqual(context["permissions"]["requestedMode"], "supervised")
        self.assertEqual(context["permissions"]["runtimeMode"], "approval-required")

    def test_localized_plan_preserves_hidden_headings_and_explicit_review_opt_out(self):
        path = self.run / "02-Implementation-Plan.md"
        _, frontmatter, body = path.read_text(encoding="utf-8").split("---", 2)
        plan = yaml.safe_load(frontmatter)
        plan["live_review"] = {"enabled": False, "reason": "User opted out for this task."}
        body = re.sub(r"^(#{2,3}) .+?( <!-- lab:[a-z-]+ -->)$",
                      r"\1 Localized title\2", body, flags=re.MULTILINE)
        artifact(path, plan, body)
        self.invoke("approve", "--gate", "A", "--confirm")
        self.assertIn("explicitly skips", self.prepare("review", success=False).stderr)
        artifact(path, plan, body.replace(" <!-- lab:decisions -->", ""))
        self.assertIn("Missing headings", self.invoke("approve", "--gate", "A", success=False).stderr)

    def test_parallel_slices_fallback_merge_review(self):
        request = self.run / "00-request.md"
        _, metadata, body = request.read_text(encoding="utf-8").split("---", 2)
        task = {**yaml.safe_load(metadata), "implementation_harnesses": ["opencode", "pi"]}
        artifact(request, task, body)
        specs = [
            {"id": "dashboard", "harness": "opencode", "branch": "feat/dashboard",
             "paths": ["dashboard/"], "todo": ["Dashboard", "Cover empty state"], "checks": ["dashboard check"]},
            {"id": "venta-model", "harness": "pi", "branch": "feat/venta-model",
             "paths": ["venta.entity.ts"], "todo": ["Sales model", "Verify storage contract"], "checks": ["sales check"]},
        ]
        self.plan(self.run, [], [{**specs[0], "paths": ["venta.entity.ts"]}, specs[1]])
        self.assertIn("Overlapping", self.invoke("approve", "--gate", "A", success=False).stderr)
        self.plan(self.run, [], [specs[0], {**specs[1], "harness": "opencode"}])
        self.assertIn("slices for pi", self.invoke("approve", "--gate", "A", success=False).stderr)
        self.plan(self.run, [], specs)
        approval = json.loads(self.invoke("approve", "--gate", "A", "--confirm").stdout)
        incomplete = self.base / "only-opencode.yml"
        incomplete.write_text("version: 1\nprofiles:\n  personal:\n    opencode: fixture-opencode\n", encoding="utf-8")
        self.assertIn("No approved pi model", self.invoke(
            "dispatch-plan", "--routing", incomplete, success=False).stderr)
        batch = json.loads(self.invoke("dispatch-plan", "--routing", self.route).stdout)["jobs"]
        self.assertEqual([job["harness"] for job in batch], ["opencode", "pi"])
        self.assertTrue(all(job["t3"]["runtimeMode"] == "auto-accept-edits" for job in batch))
        self.assertTrue(all(job["t3"]["mode"] == "async" for job in batch))
        self.assertEqual(len({job["t3"]["clientRequestId"] for job in batch}), 2)
        supervised = self.base / "supervised.json"
        config = json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))
        config["profiles"].update(yaml.safe_load(self.route.read_text(encoding="utf-8"))["profiles"])
        config["permissions"]["mode"] = "supervised"
        supervised.write_text(json.dumps(config), encoding="utf-8")
        alternative = json.loads(self.invoke("dispatch-plan", "--routing", supervised).stdout)
        self.assertEqual(alternative["permissionMode"], "supervised")
        self.assertTrue(all(job["t3"]["runtimeMode"] == "approval-required" for job in alternative["jobs"]))
        roots = [self.base / spec["id"] for spec in specs]
        for spec, root in zip(specs, roots):
            self.git(self.project, "worktree", "add", "-b", "t3/" + spec["id"], str(root))
        first, second = roots
        self.invoke("begin-slice", "--slice", "dashboard", "--routing", self.route,
                    "--integration-project", self.project, success=False)
        contexts = []
        for spec, root in zip(specs, roots):
            result = self.invoke("begin-slice", "--slice", spec["id"], "--routing", self.route,
                                 "--integration-project", self.project, project=root)
            context = json.loads(result.stdout)
            self.assertEqual(context["harness"], spec["harness"])
            self.assertEqual(self.git(root, "branch", "--show-current"), spec["branch"])
            contexts.append(context["prompt"])
        prompt_a, prompt_b = contexts
        self.assertNotIn(str(second), prompt_a)
        self.assertNotIn(str(first), prompt_b)
        self.invoke("release", "--stopped", project=first)
        location = first / ".workflow/runs/TEST-001"
        gate = json.loads((location / "gate-a.json").read_text(encoding="utf-8"))
        snapshot = json.loads(self.invoke("snapshot", project=first).stdout)
        handoff = {
            **snapshot, "schema_version": "1.1", "task_id": "TEST-001",
            "approved_artifact": "02-Implementation-Plan.md", "approved_digest": gate["plan_digest"],
            "level": "full", "data_profile": "personal", "role": "implementer",
            "stage": "implement", "approvals": ["gate-a.json"], "worktree": str(first),
            "changed_files": [], "pending": ["finish"], "next_action": "finish",
            "test_results": ["Fixture"], "from_harness": "opencode",
        }
        artifact(location / "HANDOFF.md", {**handoff, "from_harness": "pi"})
        self.assertIn("released slice writer", self.prepare("resume", "--claim", project=first, success=False).stderr)
        artifact(location / "HANDOFF.md", handoff)
        self.assertIn("Harness: pi", self.prepare("resume", "--claim", project=first).stdout)
        self.prepare("implement", "--claim", project=second, success=False)
        self.invoke("release", "--stopped", project=first)
        artifact(location / "HANDOFF.md", {**handoff, "from_harness": "pi"})
        self.assertIn("Harness: codex", self.prepare("resume", "--claim", project=first).stdout)
        self.invoke("release", "--stopped", project=first)
        self.invoke("release", "--stopped", project=second)
        for spec, root, filename in zip(specs, roots, ["dashboard/index.ts", "venta.entity.ts"]):
            file = root / filename
            file.parent.mkdir(exist_ok=True)
            file.write_text("test fixture", encoding="utf-8")
            self.git(root, "add", filename)
            self.git(root, "commit", "-m", spec["id"])
            location = root / ".workflow/runs/TEST-001"
            gate = json.loads((location / "gate-a.json").read_text(encoding="utf-8"))
            todo = location / "TODO.md"
            todo.write_text(todo.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
            artifact(location / "03-Implementation-Report.md", {
                "schema_version": "1.0", "task_id": "TEST-001", "plan_digest": gate["plan_digest"],
                "checkout_head": self.git(root, "rev-parse", "HEAD"),
                "commands": [{"command": spec["checks"][0], "cwd": ".", "status": "passed",
                              "exit_code": 0, "result": "Fixture"}],
            })
        args = ("--slice-project", first, "--slice-project", second)
        self.invoke("check-integration", "--slice-project", first, success=False)
        self.invoke("check-integration", *args)
        self.assertIn("Harness: codex", self.prepare("integrate").stdout)
        self.prepare("review", success=False)
        for spec in specs:
            self.git(self.project, "merge", "--no-ff", "--no-edit", spec["branch"])
        artifact(self.run / "03-Implementation-Report.md", {
            "schema_version": "1.0", "task_id": "TEST-001", "plan_digest": approval["plan_digest"],
            "checkout_head": self.git(self.project, "rev-parse", "HEAD"),
            "commands": [{"command": "integration fixture", "cwd": ".", "status": "passed",
                          "exit_code": 0, "result": "Fixture"}],
        })
        self.assertIn("Harness: codex", self.prepare("review").stdout)


if __name__ == "__main__":
    unittest.main()
