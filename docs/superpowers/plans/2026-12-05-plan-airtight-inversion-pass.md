# plan-airtight inversion pass — Implementation Plan

**Status:** in-progress

> **Lasting Plans:** when every task below is done, set the Status line to `completed` by running `lasting-plans complete "<this file>"` as the closing step.

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native, standing user decision). Steps use `- [ ]`.

**Goal:** Every plan hardened by plan-airtight runs a mandatory inversion pass that pins down precisely what NOT to do (user, 2026-12-05), shipped as lasting-plans 2.2.0.

**Architecture:** Docs-only skill change in two surfaces the plan writer reads — SKILL.md (new layer item 10, appended so items 1–9 keep their numbers) and references/plan-template.md (a `🚫 Do-not list` section + per-task and final-review hooks) — plus a short evidence reference, pinned by a new unittest, regenerated into `portable/`, shipped with rtc-ship.

**Tech Stack:** Markdown skills, Python unittest, `scripts/build-portable.py`, run-to-completion `rtc-ship.sh`.

**Spec (from the user + research this session):** invert, always invert; make the "what not to do" PRECISE. Evidence-derived design constraints:
1. Frame failure as **certain** ("it failed — why?"), not as possible risks (Mitchell, Russo & Pennington 1989 — effect driven by outcome certainty; Veinott, Klein & Wiggins 2010 — premortem cut overconfidence most).
2. A self-generated failure story is discounted (Newby-Clark et al. 2000) ⇒ each item must become a mechanism: a detector, placed at its step.
3. Bare negations are the instruction form LLMs follow worst (Jang et al. 2022; Truong et al. 2026; ironic-rebound 2025; Anthropic prompting guidance) ⇒ every DON'T carries its positive INSTEAD; keep the list short.

## Global Constraints

- Items 1–9 of SKILL.md keep their numbers and verbatim text (two existing tests anchor on them).
- Never hand-edit `portable/` or the plugin cache; regenerate with `scripts/build-portable.py`.
- Versions are bumped only by `rtc-ship.sh --bump-versions`, never by hand.
- Do not attribute the popular "30%" figure to Mitchell et al. as a direct finding.

## Routing (Credit Efficient Mode)

Tasks 1–3 are `cloud:design-text` — the skill wording IS the design deliverable decided in this session; expires once Task 1's pins fix the wording. Task 4 QC is `free:dispatch` (out-of-family review of the diff). Task 5 ship is `cloud:live-release` (merge/tag/release of a user-authorized release; expires when the tag is verified).

## Review Focus

1. A plan writer skims item 10 and writes bare "never X" lines → pins require DON'T/INSTEAD/DETECT/AT in both surfaces.
2. The do-not list lives only at the plan's end and the executor skips it at the step → template per-task hook repeats AT-matched lines.
3. The pass degrades to a generic risk list → pin "certainly failed" framing.
4. Item 10 lands but the description/portable copy still advertise the old layer → description pin + test_portable.
5. Evidence misquoted → reference file pinned not to state "30%" as Mitchell's result.

---

### Task 1: Red pins — `cloud:design-text`

**Files:** Create `tests/test_plan_airtight_inversion.py`

- [ ] Write tests: SKILL item `10. **Inversion pass` (section up to `## Canonical completion signal`) contains `certainly failed`, `**DON'T**`, `**INSTEAD**`, `**DETECT**`, `**AT**`, `Repeat each line inside the task it names`, `false success`; template has `## 🚫 Do-not list` between `## 🧨 Adversarial review` and `## 🏁 Final review`, with the same four labels; template per-task section mentions `Do-not`; final review mentions `Do-not`; frontmatter description contains `inversion pass`; `references/inversion-evidence.md` exists, cites the five sources and never pairs `30%` with Mitchell except as Klein's summary.
- [ ] Run `python3 tests/test_plan_airtight_inversion.py -v` → expect FAIL (item absent). Receipt: failure lines.

### Task 2: Skill + template + evidence — `cloud:design-text`

**Files:** Modify `skills/plan-airtight/SKILL.md` (description; item 8 one clause; append item 10), `skills/plan-airtight/references/plan-template.md`; Create `skills/plan-airtight/references/inversion-evidence.md`.

- [ ] Implement; run the new test → PASS; run the full suite `pytest -n auto -q tests` → all green.
- [ ] Discriminant: temporarily delete `**INSTEAD**` from item 10 (scratch copy via `sed` into the worktree file, then `git checkout` it back) → the new test goes RED; restore → GREEN. Receipt: both runs.

### Task 3: Portable + docs — `cloud:design-text`

- [ ] `scripts/build-portable.py`; README/CHANGELOG `[Unreleased]`-style entry for 2.2.0; full suite green. Commit by path.

### Task 4: Milestone QC — `free:dispatch`

- [ ] Out-of-family dispatch reviewing the diff for: bare negations left in the new text, item 10 contradicting item 7, evidence misquotes. Every finding fixed or rebutted with file:line.

### Task 5: Ship 2.2.0 — `cloud:live-release`

- [ ] `rtc-ship.sh --bump-versions <wt> 2.2.0`, commit, then `rtc-ship.sh <wt> 2.2.0 "plan-airtight: mandatory inversion pass"` in background with a fail-fast watcher; verify tag via `git ls-remote`, installed version, and dogfood: the installed SKILL.md carries item 10.
- [ ] `lasting-plans complete "<this file>"`.

## 🔒 Authority

Edits/commits/push of the feature branch: allowed. Merge/tag/release/plugin refresh of lasting-plans: allowed (user asked "/ship a new release", 2026-12-05). Live-data writes to `~/Claude-plans` beyond the closing `complete`: prohibited.

## 🚫 Do-not list (inversion pass, dogfooded)

*Premortem: it is 2026-12-12 and 2.2.0 certainly failed. Why?*

- **DON'T** renumber items 1–9 → **INSTEAD** append item 10 → **DETECT** `test_plan_airtight_gate.py` + `test_plan_airtight_playbooks.py` green → **AT** Task 2.
- **DON'T** write the new guidance as a list of bare "never" lines → **INSTEAD** every line carries INSTEAD + DETECT → **DETECT** Task 1 pins on the four labels in both surfaces → **AT** Task 2.
- **DON'T** edit `portable/` or `~/.claude/plugins/cache/` by hand → **INSTEAD** `scripts/build-portable.py`, then `claude plugin update` via rtc-ship → **DETECT** `test_portable.py`; installed SKILL.md grep after refresh → **AT** Tasks 3, 5.
- **DON'T** hand-bump VERSION/plugin.json/ROADMAP → **INSTEAD** `rtc-ship.sh --bump-versions` → **DETECT** tag_gate + `test_version_consistency.py` → **AT** Task 5.
- **DON'T** ship from the canonical checkout → **INSTEAD** this worktree → **DETECT** rtc-ship refuses canonical (exit 2) → **AT** Task 5.
- *Missed by this pass, caught by `test_portable.py` during execution:* **DON'T** build `portable/` before the version bump → **INSTEAD** bump, THEN `scripts/build-portable.py` (portable carries its own VERSION) → **DETECT** `test_portable.py` → **AT** Tasks 3, 5.
- **False success:** tests green and tag pushed, but the installed skill is the old copy → **DETECT** grep the refreshed cache's SKILL.md for `10. **Inversion pass` → **AT** Task 5.
