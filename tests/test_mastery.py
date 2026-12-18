"""Exercise the coordinator as a real CLI across independent Codex turns."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILLS = Path(os.environ.get("CODEMIND_SKILLS", Path(__file__).resolve().parents[1] / "skills"))


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "sample project"
        self.project.mkdir()
        self.home = self.project.parent / "notes"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(CODEMIND_HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, PYTHONUTF8="1")
        self.git("init", "-q")
        self.source = self.project / "rules.py"
        self.source.write_bytes(b"max_count = 2\n")
        self.git("add", "rules.py")
        self.git("commit", "-qm", "sample")
        self.rev = 0

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Sample", "-c",
                                        "user.email=sample@example.invalid", *args],
                                       env=self.env, cwd=self.project)

    def cli(self, role, script, *args):
        path = SKILLS / ("project-" + role) / "scripts" / script
        result = subprocess.run([sys.executable, "-B", str(path), "--repo", str(self.project), *args],
                                cwd=self.project.parent, env=self.env, capture_output=True,
                                encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.rev = data["revision"]
        return data

    def write(self, role, command, *args):
        return self.cli(role, "codemind.py", command, "--expect", str(self.rev), *args)

    def route(self, intent="auto", *args):
        return self.cli("mastery", "route.py", "--intent", intent, *args)

    def start_question(self):
        self.route()
        self.write("mentor", "map", "--add", "gate", "Admission", "--add", "delivery", "Delivery")
        self.write("challenge", "ask", "gate", "predict", "Count 2?", "rules.py")

    def test_baseline_then_one_lesson_and_resume(self):
        self.source.write_bytes(b"max_count = 3\n")
        decision = self.route()
        self.assertEqual((decision["skill"], decision["action"], decision["scan"]),
                         ("project-mentor", "map-and-start", "baseline"))
        self.assertEqual(self.route()["scan"], "unchanged")
        self.write("mastery", "teach", "gate", "Admission limit", "rules.py", "Predict")
        self.assertEqual(self.route()["action"], "exercise")
        self.write("mentor", "ask", "gate", "predict", "Count 3?", "rules.py")
        rev = self.rev
        self.assertEqual(self.route()["question"], "Count 3?")
        self.assertEqual(self.route("answer")["action"], "evaluate")
        self.assertEqual(self.rev, rev)
        self.assertEqual(self.git("status", "--porcelain"), b" M rules.py\n")

    def test_read_only_and_status_never_create_state(self):
        self.assertEqual(self.route("auto", "--peek")["scan"], "skipped")
        self.assertEqual(self.route("progress")["action"], "progress")
        self.assertFalse(self.home.exists())
        self.assertEqual(self.route("answer")["action"], "unmatched-answer")
        self.assertEqual(self.route("finish")["action"], "checkpoint")

    def test_inbox_survives_until_triage_and_stale_answer_is_blocked(self):
        self.start_question()
        self.source.write_bytes(b"max_count = 4\n")
        self.assertEqual(self.route("answer")["action"], "triage")
        self.assertEqual(self.route("answer")["skill"], "project-observer")
        self.write("observer", "triage", "--impact", "gate", "Limit changed")
        self.assertEqual(self.route("answer", "--peek")["action"], "revalidate")
        self.write("challenge", "ask", "gate", "predict", "Count 4?", "rules.py", "--replace")
        self.assertEqual(self.route()["question"], "Count 4?")

    def test_ignored_change_resumes_original_answer(self):
        self.start_question()
        (self.project / "notes.md").write_bytes(b"typo")
        self.assertEqual(self.route("answer")["action"], "triage")
        self.write("observer", "triage", "--ignore", "Documentation only")
        self.assertEqual(self.route("answer", "--peek")["action"], "evaluate")

    def test_branch_change_rechecks_before_grading(self):
        self.start_question()
        self.git("checkout", "-qb", "other")
        decision = self.route("answer")
        self.assertTrue(decision["discontinuity"])
        self.assertEqual(decision["action"], "triage")
        self.write("observer", "triage", "--ignore", "Same source on this branch")
        self.assertEqual(self.route("answer")["action"], "revalidate")

    def test_remediate_gap_without_losing_other_topics(self):
        self.start_question()
        self.write("challenge", "grade", "gate", "gap", "Missed inclusive limit", "Trace decision")
        self.assertEqual(self.route()["action"], "repair")
        self.assertEqual(self.route("practice")["skill"], "project-challenge")
        self.assertEqual(self.route("teach", "--topic", "delivery")["topic"], "delivery")
        self.assertEqual(self.route("sync")["action"], "report")

    def test_review_then_retest_then_move_on(self):
        self.start_question()
        self.write("challenge", "grade", "gate", "pass", "Explained limit", "Try a new case")
        self.assertEqual(self.route()["action"], "next-slice")
        self.source.write_bytes(b"max_count = 8\n")
        self.assertEqual(self.route()["action"], "triage")
        self.write("observer", "triage", "--impact", "gate", "Limit changed")
        self.assertEqual(self.route()["action"], "reconcile")
        self.write("mentor", "ack", "gate", "Learner identified the new limit")
        self.assertEqual(self.route()["action"], "transfer")
        self.assertFalse(self.cli("mentor", "codemind.py", "show")["topics"]["gate"]["current"])


    def test_checkpoint_does_not_consume_question(self):
        self.start_question()
        rev = self.rev
        for intent, action in (("finish", "checkpoint"), ("teach", "explain"),
                               ("progress", "progress"), ("auto", "resume")):
            self.assertEqual(self.route(intent)["action"], action)
            self.assertEqual(self.rev, rev)

    def test_same_tree_new_commit_requires_anchor_check(self):
        self.start_question()
        self.git("commit", "--allow-empty", "-qm", "rebuild")
        self.assertEqual(self.route("answer")["action"], "triage")
        self.write("observer", "triage", "--ignore", "Empty commit")
        self.assertEqual(self.route("answer", "--peek")["action"], "revalidate")
        self.write("mastery", "ask", "gate", "predict", "Count 2?", "rules.py", "--replace")
        self.assertEqual(self.route("answer")["action"], "evaluate")

if __name__ == "__main__":
    unittest.main()
