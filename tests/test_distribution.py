"""Keep the published documentation and three standalone packages consistent."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


class DistributionTests(unittest.TestCase):
    def test_skill_metadata_and_protocol(self):
        docs = set()
        for role in ("challenge", "mentor", "observer"):
            bundle = SKILLS / ("project-" + role)
            skill = (bundle / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill.startswith(f"---\nname: {bundle.name}\ndescription: "))
            self.assertIn("references/state.md", skill)
            self.assertIn("$" + bundle.name, (bundle / "agents/openai.yaml").read_text(encoding="utf-8"))
            docs.add((bundle / "references/state.md").read_bytes())
        self.assertEqual(len(docs), 1)

    def test_links(self):
        for md in [ROOT / "README.md", *ROOT.glob("docs/*.md"), *SKILLS.rglob("*.md")]:
            for link in re.findall(r"\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((md.parent / link.split("#")[0]).is_file(), (md.name, link))


if __name__ == "__main__":
    unittest.main()
