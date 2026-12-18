"""End-to-end state contract across three separately installed skills."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILLS = Path(os.environ.get("CODEMIND_SKILLS", Path(__file__).resolve().parents[1] / "skills"))
SCRIPTS = {name: SKILLS / ("project-" + name) / "scripts" / "codemind.py"
           for name in ("mentor", "challenge", "observer")}


class SharedStateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / "private state"
        self.repo = self.base / "sample project"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(CODEMIND_HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, PYTHONUTF8="1")
        self.git("init", "-q", self.repo)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.base, env=self.env)

    def run_cli(self, role, *args, repo=None):
        command = [sys.executable, "-B", str(SCRIPTS[role]), "--repo", str(repo or self.repo)]
        return subprocess.run(command + list(args), env=self.env, cwd=self.base,
                              capture_output=True, text=True, encoding="utf-8", timeout=20)

    def call(self, role, *args, repo=None, fails=False):
        result = self.run_cli(role, *args, repo=repo)
        if fails:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_shared_runtime_is_identical(self):
        self.assertEqual(len({path.read_bytes() for path in SCRIPTS.values()}), 1)

    def test_resume_and_project_isolation(self):
        before = self.call("mentor", "show")
        self.assertFalse(self.home.exists())
        self.call("mentor", "profile", "style", "用中文", "--expect", "0")
        self.call("mentor", "teach", "queue", "Queue ownership", "queue.py", "Check retry",
                  "--expect", "0")
        self.assertFalse(self.call("challenge", "show")["topics"]["queue"]["current"])
        self.call("challenge", "ask", "queue", "locate", "Where?", "queue.py", "--expect", "1")
        self.assertTrue(self.call("observer", "show")["topics"]["queue"]["pending"])
        self.call("challenge", "grade", "queue", "pass", "Identified producer", "Try retry",
                  "--expect", "2")
        topic = self.call("mentor", "show", "queue")["topics"]["queue"]
        self.assertEqual(topic["verified"]["locate"]["evidence"], "Identified producer")
        self.assertNotIn("question", topic)
        self.assertEqual(topic["next"], "Try retry")
        other = self.base / "other"
        self.git("init", "-q", other)
        state = self.call("observer", "show", repo=other)
        self.assertNotEqual(before["project"], state["project"])
        self.assertEqual(state["topics"], {})
        self.assertEqual(state["profile"]["preferences"], {"style": "用中文"})
        self.assertEqual(self.git("-C", self.repo, "status", "--porcelain"), b"")

    def test_map_and_stale_question(self):
        self.call("mentor", "map", "--add", "queue", "Queue", "--add", "api", "API", "--expect", "0")
        self.assertEqual(self.call("challenge", "show")["topics"]["api"]["label"], "API")
        self.call("observer", "scan")
        self.call("challenge", "ask", "queue", "predict", "Retry?", "queue.py", "--expect", "2")
        (self.repo / "queue.py").write_text("limit = 3", encoding="utf-8")
        self.call("observer", "scan")
        self.call("observer", "triage", "--impact", "queue", "Limit changed", "--expect", "4")
        self.call("challenge", "grade", "queue", "pass", "Old answer", "Next", "--expect", "5",
                  fails=True)
        self.call("challenge", "ask", "queue", "predict", "Retry now?", "queue.py", "--replace",
                  "--expect", "5")
        state = self.call("mentor", "show")
        self.assertTrue(state["topics"]["queue"]["pending"])
        self.assertEqual(state["topics"]["api"]["review"], 0)

    def test_observation_is_distinct_from_understanding(self):
        def scan():
            return self.call("observer", "scan")

        self.assertEqual(scan()["status"], "baseline")
        self.call("challenge", "ask", "queue", "predict", "Retry?", "queue.py", "--expect", "1")
        self.call("challenge", "grade", "queue", "pass", "Explained retry", "Inspect timeout",
                  "--expect", "2")
        source = self.repo / "queue.py"
        source.write_text("# comment", encoding="utf-8")
        self.assertEqual(scan()["inbox"]["paths"], ["queue.py"])
        self.call("observer", "triage", "--ignore", "comment only", "--expect", "4")
        self.assertEqual(self.call("mentor", "show")["topics"]["queue"]["current"], ["predict"])
        for value in ("limit = 1", "limit = 2"):
            source.write_text(value, encoding="utf-8")
            self.assertEqual(scan()["status"], "changed")
        pending = scan()
        self.assertEqual(pending["status"], "unchanged")
        self.assertEqual(pending["inbox"]["paths"], ["queue.py"])
        self.call("observer", "triage", "--impact", "queue", "New retry limit", "--expect", "7")
        state = self.call("mentor", "show")
        self.assertFalse(state["inbox"])
        self.assertEqual(state["topics"]["queue"]["review"], 1)
        self.call("mentor", "ack", "queue", "Discussed the limit", "--expect", "8")
        topic = self.call("challenge", "show")["topics"]["queue"]
        self.assertEqual(topic["recheck"], ["predict"])
        self.assertFalse(topic["current"])
        self.assertFalse(topic["review"])

    def test_evidence_required_for_implementation(self):
        for index, grade in enumerate(("skip", "guided", "gap", "pass")):
            self.call("challenge", "ask", "queue", "implement", "Change it", "queue.py",
                      "--expect", str(2 * index))
            args = ("grade", "queue", grade, "Patch review", "Retry", "--expect", str(2 * index + 1))
            if grade == "pass":
                self.call("challenge", *args, fails=True)
                args += ("--verification", "Patch inspected and two tests passed")
            self.call("challenge", *args)
            topic = self.call("mentor", "show")["topics"]["queue"]
            self.assertEqual(topic["current"], ["implement"] if grade == "pass" else [])
            self.assertEqual(topic["gaps"], ["implement"] if grade in ("gap", "guided") else [])

    def test_only_one_writer_wins_same_revision(self):
        def write(topic):
            return self.run_cli("mentor", "teach", topic, "Topic", "File", "Next", "--expect", "0")

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(write, ("left", "right")))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1)
        self.assertTrue(any("State changed" in r.stderr for r in results))
        state = self.call("observer", "show")
        self.assertEqual(state["revision"], 1)
        self.assertEqual(len(state["topics"]), 1)

    def test_corrupt_or_newer_data_is_preserved(self):
        self.call("observer", "scan")
        path, = (self.home / "v1" / "projects").glob("*.json")
        future = json.loads(path.read_bytes())
        future["schema"] += 1
        for broken in (b"{broken", b"{}", json.dumps(future).encode()):
            path.write_bytes(broken)
            self.call("mentor", "teach", "queue", "Topic", "File", "Next", "--expect", "1",
                      fails=True)
            self.assertEqual(path.read_bytes(), broken)

    def test_refuses_project_local_state(self):
        self.env["CODEMIND_HOME"] = str(self.repo / "progress")
        self.call("observer", "scan", fails=True)
        self.assertFalse((self.repo / "progress").exists())


if __name__ == "__main__":
    unittest.main()
