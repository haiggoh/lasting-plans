#!/usr/bin/env python3
"""plan-airtight: every hardened plan runs an inversion pass that pins down what NOT to do (user, 2026-12-05).

Evidence-derived shape (references/inversion-evidence.md): failure framed as CERTAIN (prospective
hindsight), each item converted into a mechanism (a self-written failure story is discounted), and
every prohibition paired with its positive alternative (bare negations are what LLM executors follow
worst). The rule must reach the plan writer through BOTH surfaces it reads, so both are pinned.

Usage: python3 tests/test_plan_airtight_inversion.py [-v]
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
TEMPLATE = ROOT / "skills" / "plan-airtight" / "references" / "plan-template.md"
EVIDENCE = ROOT / "skills" / "plan-airtight" / "references" / "inversion-evidence.md"
LABELS = ("**DON'T**", "**INSTEAD**", "**DETECT**", "**AT**")


def norm(path):
    return " ".join(path.read_text(encoding="utf-8").split())


def section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


class InversionPassTests(unittest.TestCase):
    def test_skill_item_10_is_the_inversion_pass(self):
        sec = section(norm(SKILL), "10. **Inversion pass", "## Canonical completion signal")
        for phrase in LABELS + ("certainly failed", "Repeat each line inside the task it names",
                                "plan-level false success", "Mandatory on every plan",
                                "A line missing its INSTEAD or DETECT is not done"):
            self.assertIn(phrase, sec, f"SKILL.md item 10 lacks: {phrase!r}")
        for escape in ("optional", "may skip", "when obvious"):
            self.assertNotIn(escape, sec.lower(), f"SKILL.md item 10 carries an escape hatch: {escape!r}")

    def test_description_advertises_the_pass(self):
        head = SKILL.read_text(encoding="utf-8").split("---")[1]
        self.assertIn("inversion pass", head)

    def test_item_10_applies_even_when_the_rest_of_the_layer_is_skipped(self):
        # user 2026-12-05: inversion on every plan, delivered as skill text (no blocking hook)
        text = norm(SKILL)
        self.assertIn("None of these? Apply item 10 alone", section(text, "## When the layer is needed", "## What the layer adds"))
        self.assertIn("beyond item 10", section(text, "## When NOT to use this", "## Branding"))
        self.assertIn("item 10 still applies", SKILL.read_text(encoding="utf-8").split("---")[1])

    def test_final_delivery_asks_about_do_not_lines(self):
        sec = section(norm(SKILL), "8. **Final delivery questions.**", "9. **Playbook integration")
        self.assertIn("Do-not", sec)

    def test_template_section_sits_between_review_and_delivery(self):
        text = norm(TEMPLATE)
        sec = section(text, "## 🚫 Do-not list", "## 🏁 Final review")
        self.assertLess(text.index("## 🧨 Adversarial review"), text.index("## 🚫 Do-not list"))
        for label in LABELS:
            self.assertIn(label, sec, f"template Do-not section lacks {label}")
        self.assertIn("certainly failed", sec)

    def test_template_repeats_lines_at_their_task_and_checks_them_at_delivery(self):
        text = norm(TEMPLATE)
        self.assertIn("Do-not", section(text, "## Per task / phase", "## 🧨 Adversarial review"))
        self.assertIn("Do-not", section(text, "## 🏁 Final review", text[-20:]))

    def test_evidence_cites_sources_and_attributes_the_30_percent_figure_to_klein(self):
        text = norm(EVIDENCE)
        for src in ("Mitchell", "Veinott", "Newby-Clark", "Jang", "Anthropic"):
            self.assertIn(src, text)
        for sentence in re.split(r"(?<=[.;])\s", text):
            if "30%" in sentence:
                self.assertIn("Klein", sentence, f"30% figure not attributed to Klein: {sentence!r}")


if __name__ == "__main__":
    unittest.main()
