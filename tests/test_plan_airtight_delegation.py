#!/usr/bin/env python3
"""plan-airtight: delegated and parallel steps are allowed in any shape, with precautions (user, 2026-12-07).

The user's rule: multi-agent work is not banned — a plan may fan work out to subagents, other
sessions, or free/local model lanes, in parallel — but every delegated step names who does it
(resolved at run time), what it may touch (an isolation mode), how it rejoins, and how it is
checked. The rule reaches the plan writer through the SKILL item, the reference menu and the
template, so all three are pinned; the text must never turn into a ban on parallel work.

Usage: python3 tests/test_plan_airtight_delegation.py [-v]
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
TEMPLATE = ROOT / "skills" / "plan-airtight" / "references" / "plan-template.md"
REF = ROOT / "skills" / "plan-airtight" / "references" / "delegated-execution.md"


def norm(path):
    return " ".join(path.read_text(encoding="utf-8").split())


def section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


class DelegationTests(unittest.TestCase):
    def item(self):
        return section(norm(SKILL), "11. **Delegated and parallel work", "## Canonical completion signal")

    def test_skill_item_11_names_the_four_questions(self):
        sec = self.item()
        for phrase in ("resolved when the step starts", "isolation mode", "by merge",
                       "rejoins", "a delegate's \"done\" is a claim", "one named owner",
                       "self-contained", "attribution", "references/delegated-execution.md"):
            self.assertIn(phrase, sec, f"SKILL.md item 11 lacks: {phrase!r}")

    def test_item_11_permits_parallel_work_instead_of_banning_it(self):
        sec = self.item().lower()
        self.assertIn("does not limit the shape", sec)
        for ban in ("never delegate", "only one agent", "must be sequential", "no parallel",
                    "optional", "may skip", "when obvious"):
            self.assertNotIn(ban, sec, f"item 11 bans or hedges: {ban!r}")

    def test_final_delivery_asks_who_did_each_delegated_step(self):
        sec = section(norm(SKILL), "8. **Final delivery questions.**", "9. **Playbook integration")
        self.assertIn("delegated step", sec)

    def test_reference_offers_the_isolation_patterns(self):
        text = norm(REF)
        for head in ("## A. One writer at a time", "## B. A worktree and branch per agent",
                     "## C. File-ownership lanes in one tree", "## D. Read-only delegates",
                     "## E. Stacked work", "## Shared runtime", "## Rejoining and checking"):
            self.assertIn(head, text, f"delegated-execution.md lacks {head!r}")
        for p in ("DETECT", "integrator"):
            self.assertIn(p, text)

    def test_reference_is_generic_for_other_users(self):
        text = REF.read_text(encoding="utf-8")
        for leak in ("_PLAYBOOKS", "free-agents", "/offload", "haiggoh", "ClaudeWorkspace",
                     "motion-pipeline", "/Users/"):
            self.assertNotIn(leak, text, f"reference leaks an owner-specific reference: {leak!r}")

    def test_skill_body_stays_within_the_word_budget(self):
        # check-code's SKILL-BUDGET hook fires once per file per session, so it can stay silent;
        # this test is the barrier (item 11 once pushed the body from 1500 to 1677 unnoticed).
        text = SKILL.read_text(encoding="utf-8")
        body = text.split("\n---\n", 1)[1]
        self.assertLessEqual(len(body.split()), 1500)

    def test_item_11_points_at_all_five_patterns(self):
        self.assertIn("A–E", self.item())

    def test_native_execution_rule_keeps_item_11_delegation(self):
        sec = section(norm(SKILL), "## Writing for the executor", "## When NOT to use this")
        self.assertIn("item 11", sec)

    def test_reference_closes_the_review_gaps(self):
        text = norm(REF)
        for phrase in ("--no-ff", "pushes only its own task branch", "concurrent use",
                       "planted positive", "--untracked-files=no", "passes to the integrator"):
            self.assertIn(phrase, text, f"delegated-execution.md lacks {phrase!r}")
        self.assertNotIn("parallelism buys little", text)

    def test_template_final_review_asks_who_did_each_delegated_step(self):
        sec = section(norm(TEMPLATE), "## 🏁 Final review and delivery", "Was the delivered artifact reread?")
        self.assertIn("delegated step", sec)

    def test_template_has_the_delegated_steps_table(self):
        text = norm(TEMPLATE)
        sec = section(text, "## 🤝 Delegated and parallel steps", "## 🛑 Phase 0")
        for col in ("Who (resolved at run time)", "May touch", "Rejoins how", "Checked how"):
            self.assertIn(col, sec)
        self.assertLess(text.index("## 🔒 Authority matrix"), text.index("## 🤝 Delegated and parallel steps"))


if __name__ == "__main__":
    unittest.main()
