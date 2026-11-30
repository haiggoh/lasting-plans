#!/usr/bin/env python3
"""plan-airtight: reaching a user-only gate = ONE question, then STOP (observation 0170).

A coordinator obeyed "R2-R4 await the user's go" by printing that line every 30 minutes for
12 hours; the gate was correct, but reported-not-asked it read as a stall. The rule must reach
the executor through BOTH surfaces it reads, inside their authority-matrix sections. The rule
text is what the executor reads verbatim, so it is pinned verbatim (whitespace-normalised for
line wraps): a negated, truncated or relocated copy fails.

Usage: python3 tests/test_plan_airtight_gate.py [-v]
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
TEMPLATE = ROOT / "skills" / "plan-airtight" / "references" / "plan-template.md"

SKILL_RULE = (
    "**Reaching a gate that needs separate user permission:** the executor asks ONE question "
    "(AskUserQuestion when interactive) naming the gate, the evidence that its prerequisites are met "
    "and the exact options — then STOP. Never restate a human gate on a recurring check-in: "
    "monitoring loops are for external state, not for a person's decision."
)
TEMPLATE_RULE = (
    "On reaching that gate the executor asks ONE question (AskUserQuestion when interactive) with the "
    "gate, the evidence its prerequisites are met and the options — then STOP. Never a recurring "
    "check-in that restates the gate: a human gate that is only reported, never asked, reads as a stall."
)


def section(path, start, end):
    text = " ".join(path.read_text(encoding="utf-8").split())
    a = text.index(start)
    return text[a:text.index(end, a)]


class GateIsAskedOnceTests(unittest.TestCase):
    def test_skill_authority_matrix_says_ask_once_then_stop(self):
        sec = section(SKILL, "2. **Authority matrix.**", "3. **Phase 0")
        self.assertTrue(SKILL_RULE in sec, "SKILL.md authority-matrix item lacks the verbatim gate rule")

    def test_template_authority_matrix_carries_the_same_rule(self):
        sec = section(TEMPLATE, "## 🔒 Authority matrix", "## 🛑 Phase 0")
        self.assertTrue(TEMPLATE_RULE in sec, "plan-template.md authority-matrix section lacks the verbatim gate rule")


if __name__ == "__main__":
    unittest.main()
