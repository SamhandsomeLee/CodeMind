"""Exercise endpoint sampling against disposable local repositories."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(os.environ.get("CODEMIND_OBSERVER_SCRIPTS",
               Path(__file__).resolve().parents[1] / "skills" / "project-observer" / "scripts"))
spec = importlib.util.spec_from_file_location("worktree", SCRIPTS / "worktree.py")
worktree = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worktree)


class WorktreeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "example@example.invalid")
        self.git("config", "user.name", "Example")
        self.git("config", "commit.gpgSign", "false")
        self.git("config", "core.autocrlf", "false")
        self.file = self.root / "sample.txt"
        self.file.write_bytes(b"start")
        self.git("add", ".")
        self.git("commit", "-qm", "seed")
        self.baseline = None

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.PIPE)

    def observe(self, status, *paths):
        self.baseline, report = worktree.scan(self.root, self.baseline)
        self.assertEqual(status, report["status"], report)
        self.assertEqual(sorted(paths), report["paths"])
        return report

    def test_repeated_edits_staging_undo_and_delete(self):
        self.file.write_bytes(b"dirty")
        first = self.observe("baseline")
        self.assertIsNone(first["old_head"])
        self.assertEqual(first["head"], self.git("rev-parse", "HEAD").decode().strip())
        self.observe("unchanged")
        self.file.write_bytes(b"again")
        self.observe("changed", "sample.txt")
        self.git("add", ".")
        self.observe("changed", "sample.txt")
        self.file.write_bytes(b"start")
        self.observe("changed", "sample.txt")
        self.git("reset", "-q", "HEAD", "--", "sample.txt")
        self.observe("changed", "sample.txt")
        self.file.unlink()
        self.observe("changed", "sample.txt")
        self.observe("unchanged")

    def test_continuity_commit_rename_and_index_untouched(self):
        self.observe("baseline")
        self.git("mv", self.file.name, "new name.cs")
        self.git("commit", "-qm", "move")
        index = self.root / ".git" / "index"
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        report = self.observe("changed", self.file.name, "new name.cs")
        self.assertNotEqual(report["old_head"], report["head"])
        self.observe("unchanged")
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))

    def test_untracked_exclusions_and_no_source_text(self):
        self.observe("baseline")
        (self.root / ".gitignore").write_text("ignored.cpp\n")
        for name in ["ignored.cpp", ".env", ".env.local", "secrets.json", "private.pem",
                     "out/a.cpp", "node_modules/x.ts", "nested/credentials.json", "file.dll",
                     "样例 1.py"]:
            target = self.root / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(b"private value")
        report = self.observe("changed", ".gitignore", "样例 1.py")
        self.assertNotIn("private value", json.dumps([self.baseline, report]))
        (self.root / "样例 1.py").write_bytes(b"different")
        self.observe("changed", "样例 1.py")

    def test_branch_rewrite_and_lost_basis(self):
        self.observe("baseline")
        self.git("checkout", "-qb", "new")
        report = self.observe("rebase")
        self.assertNotEqual(report["old_branch"], report["branch"])
        self.file.write_bytes(b"commit")
        self.git("commit", "-qam", "add")
        self.observe("changed", self.file.name)
        self.git("reset", "--hard", "HEAD^")
        self.observe("rebase")
        self.baseline["head"] = "a" * 40
        self.observe("rebase")
        self.baseline = {}
        self.observe("rebase")

    def test_no_commit_yet(self):
        self.git("checkout", "-q", "--orphan", "clean")
        self.git("rm", "-qf", self.file.name)
        self.assertIsNone(self.observe("baseline")["head"])
        self.file.write_bytes(b"new")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        self.observe("changed", self.file.name)

    def test_moving_dirty_file_preserves_previous_baseline(self):
        self.observe("baseline")
        prior = self.baseline
        self.file.write_bytes(b"one")
        original = worktree._fingerprint

        def edit_during_scan(*args):
            fingerprint = original(*args)
            self.file.write_bytes(b"changed mid-read")
            return fingerprint

        with patch.object(worktree, "_fingerprint", edit_during_scan):
            self.observe("unstable")
        self.assertEqual(prior, self.baseline)
        self.observe("changed", self.file.name)

    def test_symlink_target_is_not_read(self):
        self.observe("baseline")
        link = self.root / "link.py"
        try:
            link.symlink_to(self.file)
        except OSError:
            self.skipTest("No symlink support")
        with patch.object(worktree.os, "open", wraps=os.open) as opened:
            self.observe("changed", link.name)
        self.assertFalse(any(call.args[0] == link for call in opened.call_args_list))


if __name__ == "__main__":
    unittest.main()
