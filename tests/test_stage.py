"""Project signals come from the live Git worktree, not a commit count."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SKILLS = Path(os.environ.get("CODEMIND_SKILLS", Path(__file__).resolve().parents[1] / "skills"))
sys.path.insert(0, str(SKILLS / "project-mastery/scripts"))
try:
    import stage
finally:
    sys.path.pop(0)


class StageTests(unittest.TestCase):
    def setUp(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        isolated = patch.dict(os.environ, env, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "test project"
        self.root.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Example", "-c", "user.email=example@example.invalid", *args],
            cwd=self.root, stderr=subprocess.PIPE)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
        return path

    def expect(self, expected):
        result = stage.detect(self.root)
        self.assertEqual(result["stage"], expected, result)
        for group in ("sources", "documents", "tests", "manifests"):
            self.assertLessEqual(len(result[group]), 5)
        return result

    def test_unborn_project_through_initial_implementation(self):
        self.write(".gitignore", "local/\n")
        self.write("README.md", "")
        self.write("LICENSE", "MIT")
        self.expect("empty")
        self.write("README.md", "# 项目说明")
        self.write("文档/需求与验收.md", "项目约束")
        self.write("docs/architecture.rst", "Technical overview")
        docs = self.expect("planning")["documents"]
        self.assertIn("文档/需求与验收.md", docs)
        self.assertIn("docs/architecture.rst", docs)
        self.assertIn("README.md", docs)
        self.write("CMakeLists.txt", "project(Trial)")
        self.assertEqual(self.expect("scaffold")["manifests"], ["CMakeLists.txt"])
        self.write("src/main.cpp", "int main() { return 0; }")
        self.expect("scaffold")
        self.write("src/filter.cpp", "bool keep(int x) { return x >= 3; }")
        self.assertEqual(self.expect("implementation")["sources"][0], "src/filter.cpp")

    def test_tracked_worktree_and_deleted_source(self):
        source = self.write("core.c", "int next(int a) { return a + 1; }")
        self.git("add", ".")
        self.git("commit", "-qm", "only commit")
        index = self.root / ".git/index"
        before = index.read_bytes(), index.stat().st_mtime_ns
        self.expect("implementation")
        source.unlink()
        self.expect("empty")
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))

    def test_only_tests_and_templates(self):
        for name in ("test_rules.py", "tests/service.cpp", "FooTests.cs", "hub.spec.ts",
                     "foo_test.go", "TestLogin.java", "测试/界面.ts"):
            self.write(name, "assert check()")
        self.assertEqual(len(self.expect("scaffold")["tests"]), 5)
        for name, text in (("rules.py", "# TODO\ndef get(i: int) -> int:\n    pass"),
                           ("src/Program.cs", 'namespace Demo { class Program { static void Main() '
                                               '{ Console.WriteLine("Hello, World!"); } } }'),
                           ("main.cpp", "/* blank */\nint main()\n{ return 0; }"),
                           ("include/api.h", "void initialize(void);"),
                           ("main.rs", 'fn main() { println!("Hello, world!"); }'),
                           ("index.ts", 'export function run() { throw new Error("Not implemented"); }'),
                           ("blink.ino", "void setup() {} void loop() {}")):
            with self.subTest(name=name):
                self.write(name, text)
                self.expect("scaffold")

    def test_one_file_is_enough(self):
        for name, text in (("rules.py", "max_count = 2"),
                           ("src/App.cs", "class App { int Clamp(int x) => Math.Max(x,0); }"),
                           ("main.cpp", "int main() { return app.exec(); }"),
                           ("include/math.hpp", "inline int add(int n) { return n + 1; }"),
                           ("main.rs", "fn main() { run(); }"),
                           ("app.ts", "export const now = () => Date.now();"),
                           ("main.go", "package main\nfunc main() { start() }"),
                           ("Core/Src/filter.c", "void sample() { push(read()); }")):
            path = self.write(name, text)
            with self.subTest(name=name):
                self.assertEqual(self.expect("implementation")["sources"], [name])
            path.unlink()

    def test_descriptor_ctime_uses_the_path_recheck(self):
        name = "src/main.py"
        source = self.write(name, "def run():\n    return read_sensor()\n")
        info = source.lstat()
        opened = SimpleNamespace(st_mode=info.st_mode, st_dev=info.st_dev, st_ino=info.st_ino,
                                 st_size=info.st_size, st_mtime_ns=info.st_mtime_ns,
                                 st_ctime_ns=info.st_ctime_ns + 1)
        with patch.object(stage.os, "fstat", return_value=opened):
            self.assertEqual(stage.detect(self.root, loose=True)["stage"], "implementation")

            stamp = stage._stamp(self.root, name)
            changed = (*stamp[:4], stamp[4] + 1)
            with patch.object(stage, "_stamp", side_effect=(stamp, changed)):
                self.assertEqual(stage.detect(self.root, loose=True)["stage"], "scaffold")

            opened.st_ino += 1
            self.assertEqual(stage.detect(self.root, loose=True)["stage"], "scaffold")

    def test_exclusions_even_if_the_index_has_a_vendor_library(self):
        self.write(".gitignore", "local/\n")
        self.write("third_party/lib.c", "int x=3;")
        self.git("add", "third_party")
        for name in ("docs/build.py", "examples/main.py", "generated/boot.rs", "node_modules/ui.ts",
                     "obj/Ui.cs", "vendor/lib.py", ".env.py", "local/private.py", "credentials.go",
                     "secrets/plan.md", "client.min.js", "Dialog.Designer.cs", "moc_ui.cpp",
                     ".agents/skills/test/scripts/route.py"):
            self.write(name, "private implementation")
        with patch.object(stage, "_has_logic", side_effect=AssertionError("must not probe")):
            self.expect("empty")

    def test_avoid_symlink_files_and_directory_replacements(self):
        outside = self.root.parent / "data"
        outside.mkdir()
        target = outside / "other.py"
        target.write_bytes(b"run()")
        path = self.write("src/main.py", "run()")
        self.git("add", ".")
        path.unlink()
        path.parent.rmdir()
        try:
            path.parent.symlink_to(outside, target_is_directory=True)
            (self.root / "link.py").symlink_to(target)
        except OSError:
            self.skipTest("No symlink support")
        with patch.object(stage, "_has_logic", side_effect=AssertionError("must not read link")):
            self.expect("empty")

    def test_bounded_and_repeatable_hints(self):
        for i in range(24):
            self.write(f"src/extra{i}.py", "# placeholder")
            self.write(f"docs/chapter{i}.md", "text")
        self.write("docs/执行计划.md", "constraints")
        with patch.object(stage, "_has_logic", wraps=stage._has_logic) as probe:
            result = self.expect("scaffold")
            self.assertLessEqual(probe.call_count, 12)
        self.assertIn("docs/执行计划.md", result["documents"])
        self.assertEqual(result, self.expect("scaffold"))
        self.write("src/main.py", "run('private content')")
        result = self.expect("implementation")
        self.assertEqual(result["sources"][0], "src/main.py")
        self.assertNotIn("private content", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
