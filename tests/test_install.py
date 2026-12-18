import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "install.py"
SPEC = importlib.util.spec_from_file_location("codemind_install", SCRIPT)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)

ORIGINAL = ("project-mentor", "project-observer", "project-challenge")
BASE = ("agents/openai.yaml", "references/state.md", "scripts/codemind.py", "SKILL.md")
V1_FILES = {Path(name) / rel for name in ORIGINAL for rel in BASE}
V1_FILES.add(Path("project-observer/scripts/worktree.py"))
MASTERY_V2 = {Path("project-mastery") / rel for rel in (
    *BASE, "scripts/worktree.py", "scripts/route.py", "references/mentor.md",
    "references/observer.md", "references/challenge.md",
)}
MASTERY_FILES = MASTERY_V2 | {Path("project-mastery") / rel for rel in (
    "scripts/stage.py", "scripts/development.py", "references/development.md",
)}


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="CodeMind sandbox ")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.dest = root / "my home" / "skills"
        self.source = root / "skills"
        self.script = root / "tools" / "install.py"
        self.script.parent.mkdir()
        shutil.copyfile(SCRIPT, self.script)
        extra = {Path(name) / "private.json" for name in (*ORIGINAL, "project-mastery")}
        for rel in V1_FILES | MASTERY_FILES | extra:
            path = self.source / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(rel), encoding="utf-8")

    def cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(self.script), "--dest", str(self.dest), *args],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return result.stdout + result.stderr

    def test_preview_install_and_repeat(self):
        self.assertIn("Dry run", self.cli())
        self.assertFalse(self.dest.exists())
        self.assertIn("Installed 4", self.cli("--apply"))
        installed = {p.relative_to(self.dest) for p in self.dest.rglob("*") if p.is_file()}
        self.assertEqual(installed, V1_FILES | MASTERY_FILES)
        self.assertIn("Installed 0", self.cli("--apply"))

    def test_v1_upgrade_adds_only_mastery(self):
        before = {}
        for rel in V1_FILES:
            target = self.dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.source / rel, target)
            before[target] = target.read_bytes(), target.stat().st_mtime_ns
        preview = self.cli()
        self.assertEqual(preview.count("UNCHANGED "), 3)
        self.assertIn("INSTALL " + str(self.dest / "project-mastery"), preview)
        self.assertFalse((self.dest / "project-mastery").exists())
        self.assertIn("Installed 1", self.cli("--apply"))
        for path, original in before.items():
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)
        for rel in MASTERY_FILES:
            self.assertEqual((self.dest / rel).read_bytes(), (self.source / rel).read_bytes())

    def stock_v2(self):
        # Exercise the upgrade from a source archive without requiring Git history.
        mastery = self.dest / "project-mastery"
        old = {}
        for rel in MASTERY_V2:
            path = self.dest / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            data = b"v2:" + rel.as_posix().encode()
            path.write_bytes(data)
            old[path.relative_to(mastery).as_posix()] = data
        settings = mock.patch.multiple(installer, SOURCE=self.source,
                                       MASTERY_V2=installer.fingerprint(old))
        settings.start()
        self.addCleanup(settings.stop)
        return mastery

    def test_v2_upgrade_preview_backup_and_repeat(self):
        mastery = self.stock_v2()
        cache = mastery / "scripts/__pycache__/route.cpython-311.pyc"
        cache.parent.mkdir()
        cache.write_bytes(b"cache")
        with mock.patch("builtins.print") as output:
            installer.install(self.dest)
            self.assertIn("UPGRADE", str(output.call_args_list))
            self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])
            self.assertEqual(list(self.dest.iterdir()), [mastery])
            installer.install(self.dest, apply=True)
            self.assertIn("BACKUP", str(output.call_args_list))
            installer.install(self.dest, apply=True)
        folder, = self.dest.parent.glob(".codemind-backup-v0.2.0-*")
        for rel in MASTERY_V2:
            self.assertEqual((folder / rel).read_bytes(), b"v2:" + rel.as_posix().encode())
        self.assertEqual((folder / cache.relative_to(self.dest)).read_bytes(), b"cache")
        for rel in MASTERY_FILES | V1_FILES:
            self.assertEqual((self.dest / rel).read_bytes(), (self.source / rel).read_bytes())

    def test_v2_upgrade_rejects_edits_extra_files_and_unexpected_cache(self):
        mastery = self.stock_v2()
        for rel in ("notes.md", "scripts/__pycache__/notes.txt", "SKILL.md"):
            path = mastery / rel
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"local")
            with mock.patch("builtins.print"), self.assertRaisesRegex(ValueError, "Conflict"):
                installer.install(self.dest, apply=True)
            self.assertEqual(path.read_bytes(), b"local")
            self.assertEqual(list(self.dest.iterdir()), [mastery])
            path.unlink()

    def test_v2_upgrade_restores_original_on_failed_swap(self):
        mastery = self.stock_v2()
        original = Path.rename

        def fail_swap(path, target):
            if path.name == "incoming":
                raise OSError("swap failed")
            return original(path, target)

        with mock.patch.object(Path, "rename", fail_swap), mock.patch("builtins.print"), \
                self.assertRaisesRegex(OSError, "swap failed"):
            installer.install(self.dest, apply=True)
        self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])
        self.assertEqual(list(self.dest.iterdir()), [mastery])
        for rel in MASTERY_V2:
            self.assertEqual((self.dest / rel).read_bytes(), b"v2:" + rel.as_posix().encode())

    def test_v2_upgrade_rechecks_before_replacing(self):
        mastery = self.stock_v2()
        original = Path.rename

        def concurrent_edit(path, target):
            if path == mastery:
                (path / "SKILL.md").write_bytes(b"late edit")
            return original(path, target)

        with mock.patch.object(Path, "rename", concurrent_edit), mock.patch("builtins.print"), \
                self.assertRaisesRegex(ValueError, "changed during upgrade"):
            installer.install(self.dest, apply=True)
        self.assertEqual(list(self.dest.iterdir()), [mastery])
        self.assertEqual((mastery / "SKILL.md").read_bytes(), b"late edit")

    def test_custom_mastery_blocks_install_before_any_write(self):
        shutil.copytree(self.source / "project-mastery", self.dest / "project-mastery")
        target = self.dest / "project-mastery/scripts/route.py"
        target.write_bytes(b"local customization")
        self.assertIn("Conflict", self.cli("--apply", success=False))
        self.assertEqual(target.read_bytes(), b"local customization")
        self.assertEqual(list(self.dest.iterdir()), [self.dest / "project-mastery"])

    def test_existing_custom_skill_prevents_partial_install(self):
        existing = self.dest / "project-challenge" / "SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"personal")
        self.assertIn("Conflict", self.cli("--apply", success=False))
        self.assertEqual(existing.read_bytes(), b"personal")
        self.assertEqual(list(self.dest.iterdir()), [existing.parent])

    def test_missing_file_fails_before_writing(self):
        (self.source / "project-observer/scripts/worktree.py").unlink()
        self.assertIn("Missing source", self.cli("--apply", success=False))
        self.assertFalse(self.dest.exists())

    def test_links_rejected_at_both_ends(self):
        try:
            self.dest.parent.symlink_to(self.source, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        self.assertIn("Refusing link", self.cli("--apply", success=False))
        self.dest.parent.unlink()
        source = self.source / "project-mentor/SKILL.md"
        source.unlink()
        source.symlink_to(self.script)
        self.assertIn("Refusing link", self.cli("--apply", success=False))
        self.assertFalse(self.dest.exists())

    def test_rollback_preserves_user_data(self):
        self.dest.mkdir(parents=True)
        progress = self.dest / "unrelated.json"
        progress.write_bytes(b"personal")
        original = Path.open

        def failing_open(path, mode="r", **kwargs):
            if mode == "xb" and path.name == "worktree.py":
                raise OSError("simulated failure")
            return original(path, mode, **kwargs)

        with mock.patch.object(installer, "SOURCE", self.source), \
                mock.patch.object(Path, "open", failing_open), \
                mock.patch("builtins.print"), self.assertRaisesRegex(OSError, "simulated"):
            installer.install(self.dest, apply=True)
        self.assertEqual(list(self.dest.iterdir()), [progress])
        self.assertEqual(progress.read_bytes(), b"personal")


if __name__ == "__main__":
    unittest.main()
