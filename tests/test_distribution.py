"""Keep the published documentation and four standalone packages consistent."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
MASTERY = SKILLS / "project-mastery"
ROLES = ("challenge", "mentor", "observer")


class DistributionTests(unittest.TestCase):
    def test_skill_metadata_and_protocol(self):
        for role in (*ROLES, "mastery"):
            bundle = SKILLS / ("project-" + role)
            skill = (bundle / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill.startswith(f"---\nname: {bundle.name}\ndescription: "))
            self.assertIn("references/state.md", skill)
            self.assertIn("$" + bundle.name, (bundle / "agents/openai.yaml").read_text(encoding="utf-8"))
            for rel in ("references/state.md", "scripts/codemind.py"):
                self.assertEqual((bundle / rel).read_bytes(), (MASTERY / rel).read_bytes(),
                                 (role, rel))
        self.assertEqual((SKILLS / "project-observer/scripts/worktree.py").read_bytes(),
                         (MASTERY / "scripts/worktree.py").read_bytes())

    def test_mastery_roles_match_specialist_skills(self):
        for role in ROLES:
            original = (SKILLS / f"project-{role}/SKILL.md").read_text(encoding="utf-8")
            body = original.split("\n---\n", 1)[1].strip()
            bundled = (MASTERY / f"references/{role}.md").read_text(encoding="utf-8")
            self.assertEqual(bundled.strip(), body.replace("(references/state.md)", "(state.md)"),
                             role)

    def test_links(self):
        for md in [ROOT / "README.md", *ROOT.glob("docs/*.md"), *SKILLS.rglob("*.md")]:
            for link in re.findall(r"\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((md.parent / link.split("#")[0]).is_file(), (md.name, link))


if __name__ == "__main__":
    unittest.main()
