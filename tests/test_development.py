"""A learning session can start before the first commit and survive a code handoff."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILLS = Path(os.environ.get("CODEMIND_SKILLS", Path(__file__).resolve().parents[1] / "skills"))
EXPECTED = "Discard responses after cancellation"
ANCHOR = "需求.md#cancel"
IMPL = ("--actual", "Handler checks cancellation before publish", "--source", "worker.py#deliver")


class DevelopmentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "sample project"
        self.repo.mkdir()
        self.home = self.repo.parent / "private notes"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(CODEMIND_HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, PYTHONUTF8="1")
        self.git("init", "-q")
        self.doc = self.repo / "需求.md"
        self.source = self.repo / "worker.py"
        self.rev = 0

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Example", "-c",
                                        "user.email=example@example.invalid", *args],
                                       cwd=self.repo, env=self.env)

    def cli(self, script, *args, role="mastery", reject=False):
        tool = SKILLS / ("project-" + role) / "scripts" / (script + ".py")
        run = subprocess.run([sys.executable, "-B", str(tool), "--repo", str(self.repo), *args],
                             cwd=self.repo.parent, env=self.env, capture_output=True,
                             encoding="utf-8", timeout=15)
        if reject:
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertNotIn("Traceback", run.stderr)
            return
        self.assertEqual(run.returncode, 0, run.stderr)
        data = json.loads(run.stdout)
        self.rev = data["revision"]
        return data

    def write(self, command, *args, role="mastery"):
        return self.cli("codemind", command, "--expect", str(self.rev), *args, role=role)

    def track(self, status, *args, reject=False):
        return self.cli("development", "--expect", str(self.rev), "track", "cancel",
                        status, EXPECTED, ANCHOR, "--milestone", "M1", *args, reject=reject)

    def implement(self):
        self.source.write_bytes(b"def deliver(cancelled):\n    if not cancelled: publish()\n")

    def test_ephemeral_first_visit_recognizes_each_start_without_writing(self):
        for path, data, action in [
                (None, "", "discover-goal"),
                (self.doc, EXPECTED, "plan-and-start"),
                (self.source, "def deliver(): pass", "trace-boundary"),
                (self.source, "def deliver(): publish()", "map-and-start")]:
            with self.subTest(action=action):
                if path:
                    path.write_text(data, encoding="utf-8")
                result = self.cli("route", "--peek")
                self.assertEqual(result["action"], action)
                self.assertEqual(result["scan"], "skipped")
                self.assertFalse(self.home.exists())

    def test_follow_plan_through_first_commit_then_verify_the_target_ability(self):
        self.assertEqual(self.cli("route")["stage"], "empty")
        self.doc.write_text(EXPECTED, encoding="utf-8")
        self.assertEqual(self.cli("route")["action"], "triage")
        self.write("triage", "--ignore", "Initial requirement with no previous claim")
        self.assertEqual(self.cli("route", "--peek")["action"], "plan-and-start")
        self.assertEqual(self.track("planned", "--target", "design")["learning_gap"], 0)
        self.write("ask", "cancel", "design", "Who should discard a late response?", ANCHOR)
        self.source.write_bytes(b"def deliver(): pass\n")
        self.assertEqual(self.cli("route")["stage"], "scaffold")
        self.write("triage", "--ignore", "Only a declaration")
        self.assertEqual(self.cli("route")["action"], "compare-decision")
        self.track("aligned", *IMPL, reject=True)
        self.track("planned")
        self.assertEqual(self.cli("route")["action"], "resume")
        self.write("grade", "cancel", "pass", "Identified boundary", "Locate the handler")
        self.implement()
        self.git("add", ".")
        self.git("commit", "-qm", "first implementation")
        current = self.cli("route")
        self.assertEqual((current["origin"], current["stage"]), ("empty", "implementation"))
        self.assertEqual(current["refresh"], ["cancel"])
        self.write("triage", "--ignore", "Existing design prediction still holds")
        self.assertEqual(self.track("aligned", *IMPL)["learning_gap"], 1)
        self.assertEqual(self.cli("route")["action"], "exercise")
        self.write("ask", "cancel", "locate", "Where is this decided?", "worker.py")
        self.write("grade", "cancel", "pass", "Located deliver guard", "Try timeout", role="challenge")
        self.assertEqual(self.cli("route")["learning_gap"], 0)
        topic = self.cli("codemind", "show", "cancel")["topics"]["cancel"]
        self.assertEqual(topic["decision"]["milestone"], "M1")
        self.assertEqual(topic["decision"]["target"], "locate")
        self.assertEqual(set(topic["verified"]), {"design", "locate"})
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_changed_uncommitted_source_requires_new_comparison_before_grading(self):
        self.doc.write_text(EXPECTED, encoding="utf-8")
        self.implement()
        self.assertEqual(self.cli("route")["mode"], "existing")
        self.track("aligned", *IMPL)
        self.write("ask", "cancel", "predict", "Can a late response reach the UI?", "worker.py")
        self.source.write_bytes(b"def deliver(cancelled): publish()\n")
        self.track("aligned", *IMPL, reject=True)  # No scan since the edit.
        self.cli("codemind", "scan", role="observer")
        self.assertEqual(self.cli("route", "--intent", "answer")["action"], "triage")
        self.track("aligned", *IMPL, reject=True)  # Pending paths.
        self.write("triage", "--impact", "cancel", "Handler now publishes unconditionally")
        self.assertEqual(self.cli("route", "--peek")["action"], "compare-decision")
        result = self.track("diverged", "--source", "worker.py#deliver", "--actual", "Always publishes")
        self.assertEqual(result["decisions"]["diverged"], 1)
        self.assertEqual(self.cli("route", "--intent", "answer")["action"], "revalidate")
        self.assertEqual(self.cli("route", "--intent", "finish")["action"], "checkpoint")
        self.assertIn("question", self.cli("codemind", "show", "cancel")["topics"]["cancel"])

    def test_old_v1_record_keeps_open_question_and_rejects_stale_writes(self):
        self.implement()
        self.cli("codemind", "scan", role="observer")
        self.write("ask", "cancel", "locate", "Which function?", "worker.py", role="mentor")
        prior = self.rev
        self.assertNotIn("development", self.cli("codemind", "show"))
        self.assertEqual(self.cli("route")["question"], "Which function?")
        migrated = self.rev
        self.cli("development", "--expect", str(prior), "track", "cancel", "planned",
                 EXPECTED, "user", reject=True)
        self.assertEqual(self.cli("route")["revision"], migrated)
        self.assertIn("development", self.cli("codemind", "show", role="observer"))

    def test_invalid_evidence_never_changes_the_record(self):
        self.implement()
        self.doc.write_text(EXPECTED, encoding="utf-8")
        rev = self.cli("route")["revision"]
        self.track("diverged", reject=True)
        self.track("planned", *IMPL, reject=True)
        (self.repo.parent / "outside.py").write_bytes(b"42")
        for name in ("absent.py", "../outside.py", ".git/config", ANCHOR):
            self.track("aligned", "--actual", "Checked", "--source", name, reject=True)
        self.assertEqual(self.cli("route")["revision"], rev)
        self.assertEqual(self.cli("codemind", "show")["topics"], {})

    def test_correction_is_snapshot_scoped_and_branch_change_rechecks_decisions(self):
        self.doc.write_text(EXPECTED, encoding="utf-8")
        self.source.write_bytes(b"print('Welcome to the template')\n")
        self.assertEqual(self.cli("route")["stage"], "implementation")
        self.cli("development", "--expect", str(self.rev), "correct", "scaffold",
                 "worker.py is the untouched template")
        self.assertEqual(self.cli("route")["action"], "trace-boundary")
        self.implement()
        self.git("add", ".")
        self.git("commit", "-qm", "worker")
        self.assertEqual(self.cli("route")["stage"], "implementation")
        self.write("triage", "--ignore", "First implementation")
        self.track("aligned", *IMPL)
        self.git("checkout", "-qb", "alternative")
        branch = self.cli("route")
        self.assertTrue(branch["discontinuity"])
        self.assertEqual(branch["decisions"]["aligned"], 0)
        self.assertEqual(branch["refresh"], ["cancel"])


    def test_before_git_initialization_only_give_a_read_only_start(self):
        plain = self.repo.parent / "before git"
        plain.mkdir()
        self.repo = plain
        first = self.cli("route")
        self.assertEqual((first["scan"], first["action"]), ("no-git", "discover-goal"))
        (plain / "docs").mkdir()
        (plain / "docs/方案.md").write_text("M1 launch", encoding="utf-8")
        self.assertEqual(self.cli("route")["action"], "plan-and-start")
        self.assertFalse(self.home.exists())
        self.assertFalse((plain / ".git").exists())

    def test_new_feature_in_existing_system_and_unrelated_answer(self):
        self.doc.write_text(EXPECTED, encoding="utf-8")
        (self.repo / "other.py").write_text("limit = 8", encoding="utf-8")
        self.cli("route")
        self.track("planned")
        self.write("ask", "limit", "predict", "How many?", "other.py")
        self.implement()
        self.assertEqual(self.cli("route")["refresh"], ["cancel"])
        self.write("triage", "--ignore", "Previously no code claim")
        self.assertEqual(self.cli("route", "--intent", "answer")["action"], "evaluate")
        self.assertEqual(self.cli("route", "--intent", "sync")["action"], "compare-decision")
        self.assertEqual(self.track("aligned", *IMPL)["learning_gap"], 1)

    def test_missing_design_cannot_be_used_as_current_evidence(self):
        self.doc.write_text(EXPECTED, encoding="utf-8")
        self.implement()
        self.cli("route")
        self.track("aligned", *IMPL)
        self.doc.unlink()
        self.cli("route")
        self.write("triage", "--impact", "cancel", "Plan unavailable")
        self.track("aligned", *IMPL, reject=True)
        self.assertEqual(self.track("uncertain")["decisions"]["uncertain"], 1)
        self.assertNotEqual(self.cli("route")["action"], "compare-decision")


if __name__ == "__main__":
    unittest.main()
