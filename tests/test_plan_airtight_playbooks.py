#!/usr/bin/env python3
"""plan-airtight: playbook integration is a standard step, fitted to the plan (user, 2026-12-02).

The user had to ask for "integrate our playbooks (particularly QC)" on every plan. The rule must
reach the plan writer through BOTH surfaces it reads: SKILL.md's list of what the layer adds, and
the template's section the plan fills in. The fit test and the forward-rule clause are the parts
that keep it from being applied wholesale or only as after-the-fact cleanup, so they are pinned.

Usage: python3 tests/test_plan_airtight_playbooks.py [-v]
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
TEMPLATE = ROOT / "skills" / "plan-airtight" / "references" / "plan-template.md"


def norm(path):
    return " ".join(path.read_text(encoding="utf-8").split())


def section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


class PlaybookIntegrationTests(unittest.TestCase):
    def test_skill_lists_playbook_integration_as_a_layer_item(self):
        sec = section(norm(SKILL), "9. **Playbook integration", "## Canonical completion signal")
        for phrase in ("whose stated scope matches work this plan actually does",
                       "mark as mandatory always applies",
                       "rules for NEW work",
                       "it never widens the scope to retrofit existing code",
                       "Zero applied is a valid outcome",
                       "HISTORICAL"):
            self.assertIn(phrase, sec, f"SKILL.md item 9 lacks: {phrase!r}")

    def test_template_has_a_playbooks_applied_section(self):
        sec = section(norm(TEMPLATE), "## 📚 Playbooks applied", "## 🔒 Authority matrix")
        self.assertIn("the task(s) it shapes", sec)


if __name__ == "__main__":
    unittest.main()
