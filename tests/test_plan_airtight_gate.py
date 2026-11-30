#!/usr/bin/env python3
"""plan-airtight: reaching a user-only gate = ONE question, then STOP (observation 0170).

A coordinator obeyed "R2-R4 await the user's go" by printing that line every 30 minutes for
12 hours; the gate was correct, but reported-not-asked it read as a stall. The rule must reach
the executor through BOTH surfaces it reads: the skill and the plan template.

Usage: python3 tests/test_plan_airtight_gate.py [-v]
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
TEMPLATE = ROOT / "skills" / "plan-airtight" / "references" / "plan-template.md"
MUST = ("ONE question", "then STOP", "recurring check-in")


class GateIsAskedOnceTests(unittest.TestCase):
    def _assert_rule(self, path):
        text = " ".join(path.read_text(encoding="utf-8").split())  # survive line wraps
        for phrase in MUST:
            self.assertTrue(phrase in text, f"{path.name} lacks {phrase!r}")

    def test_skill_authority_matrix_says_ask_once_then_stop(self):
        self._assert_rule(SKILL)

    def test_template_carries_the_same_rule(self):
        self._assert_rule(TEMPLATE)


if __name__ == "__main__":
    unittest.main()
