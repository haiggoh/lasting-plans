"""Doc-consistency pins for obs 0160 / 0176 / 0178 / 0182 / 0184: the receipts-and-gates
rules live in references/receipts-and-gates.md (SKILL.md is at its 1500-word cap, so the
body only links the file), the link is reachable from SKILL.md, and the reference stays
generic (no owner-specific paths)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
REF = ROOT / "skills" / "plan-airtight" / "references" / "receipts-and-gates.md"


def _body(path):
    return path.read_text(encoding="utf-8").split("\n---\n", 1)[1]


def test_receipts_reference_exists_with_all_five_rules():
    text = REF.read_text(encoding="utf-8")
    for head in ("## Shared-state receipts decay", "## Gates belong in the step list",
                 "## Symptom-first red tests", "## Numeric targets vs permitted moves",
                 '## "Has X landed" gates'):
        assert head in text, f"receipts-and-gates.md lacks {head!r}"
    for phrase in ("re-verification", "NO-SUCH-REF", "git cherry", "REPORTED SYMPTOM",
                   "constraint X beats target Y", "header but absent from the task steps"):
        assert phrase in text, f"missing key phrase {phrase!r}"


def test_skill_body_links_the_reference_and_stays_in_budget():
    body = _body(SKILL)
    assert "references/receipts-and-gates.md" in body
    assert "header but absent from the task steps" in body  # obs 0176 adversarial line, in-body
    assert len(body.split()) <= 1500


def test_reference_is_generic_for_other_users():
    text = REF.read_text(encoding="utf-8")
    for leak in ("_PLAYBOOKS", "free-agents", "/offload", "haiggoh", "ClaudeWorkspace",
                 "motion-pipeline", "/Users/", "~/.claude"):
        assert leak not in text, f"reference leaks an owner-specific reference: {leak!r}"
