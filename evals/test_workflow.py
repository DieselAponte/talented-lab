import json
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
        self.invoke("prepare", "--stage", "plan", success=False)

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
        self.assertIn("Harness: pi", self.prepare("review").stdout)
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
        self.assertIn("Harness: codex", self.prepare("closeout").stdout)

    def git(self, path, *args):
        result = subprocess.run(
            ["git", "-C", str(path), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.invalid", *args],
            text=True, capture_output=True, check=True)
        return result.stdout.strip()

    def test_parallel_slices_fallback_merge_review(self):
        specs = [
            {"id": "dashboard", "harness": "opencode", "branch": "feat/dashboard",
             "paths": ["dashboard/"], "todo": ["Dashboard"], "checks": ["dashboard check"]},
            {"id": "venta-model", "harness": "pi", "branch": "feat/venta-model",
             "paths": ["venta.entity.ts"], "todo": ["Sales model"], "checks": ["sales check"]},
        ]
        self.plan(self.run, [], [{**specs[0], "paths": ["venta.entity.ts"]}, specs[1]])
        self.assertIn("Overlapping", self.invoke("approve", "--gate", "A", success=False).stderr)
        self.plan(self.run, [], specs)
        approval = json.loads(self.invoke("approve", "--gate", "A", "--confirm").stdout)
        roots = [self.base / spec["id"] for spec in specs]
        for spec, root in zip(specs, roots):
            self.git(self.project, "worktree", "add", "-b", spec["branch"], str(root))
            self.invoke("bind-slice", "--slice", spec["id"], "--slice-project", root)
        first, second = roots
        prompt_a = self.prepare("implement", "--claim", project=first).stdout
        prompt_b = self.prepare("implement", "--claim", project=second).stdout
        self.assertIn("Harness: opencode", prompt_a)
        self.assertIn("Harness: pi", prompt_b)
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
        self.assertIn("Harness: pi", self.prepare("review").stdout)


if __name__ == "__main__":
    unittest.main()
