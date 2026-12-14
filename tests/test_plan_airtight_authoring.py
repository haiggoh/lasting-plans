"""2.7.0 doc pins: the authoring-probes rules live in references/authoring-probes.md (SKILL.md
body is at its 1500-word cap, so item 1 only links it), the link is reachable from SKILL.md,
the reference names the `probe` subcommand that enforces it, and it stays generic."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "plan-airtight" / "SKILL.md"
REF = ROOT / "skills" / "plan-airtight" / "references" / "authoring-probes.md"


def _body(path):
    return path.read_text(encoding="utf-8").split("\n---\n", 1)[1]


def test_reference_has_all_five_rules():
    text = REF.read_text(encoding="utf-8")
    for head in ("## Probe every named path and command", "## A correction is a new claim",
                 "## Trace reachability for every new state", "## Integrate a review in place",
                 "## Review by dry walk, and review the last version"):
        assert head in text, f"authoring-probes.md lacks {head!r}"
    for phrase in ("lasting-plans probe", "entry → caller", "grep the\nplan for each superseded",
                   "covers only the\nversion it saw"):
        assert phrase in text, f"missing key phrase {phrase!r}"


def test_item_one_links_the_reference_within_budget():
    body = _body(SKILL)
    item1 = body.split("1. **Self-contained context.**", 1)[1].split("\n2. ", 1)[0]
    assert "references/authoring-probes.md" in item1
    assert len(body.split()) <= 1500


def test_probe_subcommand_named_in_reference_exists():
    import sys
    sys.path.insert(0, str(ROOT / "lib"))
    from lasting_plans import cli
    choices = cli.build_parser()._subparsers._group_actions[0].choices
    assert "probe" in choices


def test_reference_is_generic_for_other_users():
    text = REF.read_text(encoding="utf-8")
    for leak in ("_PLAYBOOKS", "free-agents", "/offload", "haiggoh", "ClaudeWorkspace",
                 "motion-pipeline", "/Users/", "~/.claude", "rtc-ship"):
        assert leak not in text, f"reference leaks an owner-specific reference: {leak!r}"
