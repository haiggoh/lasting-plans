"""plan-airtight baseline practice #5 and the dependency-floor policy it links (2.4.0).

Pins: entry #5 exists with its six rules' anchors, every relative link in baseline-practices.md
resolves to a file (the known-bad check: delete the policy link and this goes RED), the policy
keeps its six sections, and SKILL.md names the topic in its baseline list.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "skills" / "plan-airtight" / "references"
BASELINE = REFS / "baseline-practices.md"
POLICY = REFS / "dependency-floor.md"
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"


def entry5():
    text = BASELINE.read_text()
    m = re.search(r"^## 5\. .*?(?=^## |\Z)", text, re.M | re.S)
    return m.group(0) if m else ""


class Entry5(unittest.TestCase):
    def test_entry_exists(self):
        self.assertIn("Graceful degradation and the dependency floor", entry5())

    def test_entry_links_the_policy(self):
        self.assertIn("](dependency-floor.md)", entry5())

    def test_entry_carries_each_rule(self):
        body = entry5()
        for anchor in ("lazily", "VISIBLE", "sys.modules[name] = None", "python_floor",
                       "root-free", "never hides a real bug"):
            self.assertIn(anchor, body, anchor)


class Links(unittest.TestCase):
    def test_relative_links_resolve(self):
        # anchored links (file.md#section) count too; a URL (has ':') is not a file link
        for target in re.findall(r"\]\(([^)#:]+)(?:#[^)]*)?\)", BASELINE.read_text()):
            self.assertTrue((REFS / target).is_file(), target)


class Policy(unittest.TestCase):
    def test_six_sections(self):
        heads = re.findall(r"^## (.+)$", POLICY.read_text(), re.M)
        for h in ("Floors", "Inventory", "Install chain", "Route per dependency",
                  "When a dependency is missing", "What a repo declares"):
            self.assertIn(h, heads)

    def test_policy_states_the_floor_values(self):
        # Task 1 "Produces": the values Task 2's gate and Task 6's entry consume
        text = POLICY.read_text()
        for value in ('"python_floor": "3.9"', '"shell_floor": "3.2"', "`/bin/bash` **3.2**", "Python **3.9**"):
            self.assertIn(value, text)

    def test_skill_names_the_topic(self):
        self.assertIn("dependency floors", SKILL.read_text())


if __name__ == "__main__":
    unittest.main()
