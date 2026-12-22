# Changelog

## [2.7.2] — 2026-12-22 — SessionStart no longer hits its 60 s cap

### Fixed
- **The SessionStart hook ran into its 60 s timeout** (4 sessions, 2026-12-21/22). Each
  `Library()` load opens every sidecar (681 here); while on-access scanning stalled the machine,
  each open cost ~25 ms, and the hook loaded the library three times (once itself, twice in the
  catch-up scan): ~54 s measured. With a live, current watcher the hook now skips the catch-up
  scan and loads nothing, because the watcher already scans on start, on change and on interval
  (the same reasoning that dropped the hook's repair pass in 2026-12-13). Measured at the same load:
  54 s → 5.8 s. A 45 s internal deadline is the backstop: whatever stalls, the hook exits 0
  before the harness cancels it.

## [2.7.1] — 2026-12-15 — probe no longer skips commands with quoted arguments

### Fixed
- **`lasting-plans probe` skipped every command with a quoted argument.** 2.7.0 treated any
  backticked token containing a quote as a config value and skipped it whole, so
  `` `some-tool <dir> "<title>"` `` was never checked — which hid the very defect probe was
  built to catch (a plan naming a command that does not exist). Quoted text is now blanked
  instead, so the command and its path arguments are still probed; expressions such as
  `` `user.name = "x"` `` or `` `a == b` `` are recognised by their operator and skipped.

## [2.7.0] — 2026-12-14 — probe: authoring-time barrier for plan handoff

### Added
- **`lasting-plans probe <plan>`** — an authoring-time barrier for plans about to be handed to
  another session: every backticked path and command a plan names must exist, and every file it
  hands over must be committed, because a worktree cut from HEAD does not carry untracked or
  dirty files. Exit 1 on any MISSING/UNTRACKED/DIRTY/IGNORED/NOGIT finding, and on zero probeable
  tokens (an empty extraction proves nothing). Measured 2026-12-14: two free models wrote and
  cross-reviewed a plan that named a nonexistent `rtc-ship` CLI and lived untracked in the repo
  its executor branched from; the tool flags both shapes on that real pre-v4 plan.
- **`skills/plan-airtight/references/authoring-probes.md`** — authoring-time probes (label each
  fact "confirmed live"), a correction is a new claim, a reachability trace per new state,
  in-place review integration, and a dry-walk review brief; linked from the skill's item 1.

### Fixed
- Probe semantics after two independent QC rounds (36 tests, all mutation-drilled): a negation
  binds to the token it precedes within its clause (the replacement claim in "There is no `x`,
  use `y` instead" is probed); root-level files with letter-initial extensions (`spec.md`,
  `.gitignore`) are probed as paths while version/ref shapes (`v1.0`, `release/v2.0`) are not;
  dirty plans fail like untracked ones; gitignored inputs get their own IGNORED status; handed-over
  directories are flagged; a plan outside any repo fails with NOGIT; shell builtins pass while
  their targets (`cd docs/absent`, `source .profile`, `command -v <name>`) stay probed; commands
  chained after `&&`/`;`/`||` are each probed; path-first commands check their file arguments,
  including `--key=value` tails; redirect targets (` > out.txt`) are created, not claimed; output
  is ASCII-safe.

## [2.6.3] — 2026-12-13 — door-kit shim no longer loops on itself

### Fixed
- **`bin/door-kit` can no longer exec itself.** The shim ended in a bare `exec door-kit "$@"`. When it, or another plugin's identical shim, came first on PATH, it re-exec'd itself forever, and a ship's `door-kit check` gate hung with no output (2026-12-13: 17 min). It is now a verbatim copy of run-to-completion's `install/door-kit-shim.sh` (1.16.1). That shim skips its own directory and every shim on PATH, execs the real tool, and exits 127 with one line when only shims are found.

## [2.6.2] — 2026-12-13 — repair loop fix: real "(N)" copies are not wedge junk; SessionStart no longer waits on repair

### Fixed

- **The stale_wedge / re-mirror repair loop.** A `name (2).md` copy that exists in the source
  under its own name is a live document, but `stale_wedge` matched it by name alone: repair
  `git rm`'d it, the next scan mirrored it back, `archive_missing` restored the base — every few
  minutes, forever (measured: 69,541 repair records, 94,312 repair backups, 9 commits per pass).
  Such copies are now skipped; real crash wedges (source named after the base) are still flagged.
  Sandbox replay on a copy of a real looping archive: 3 one-time restores, then 0 commits per pass.
- **SessionStart blocked for its full 60 s timeout.** The hook ran its own repair pass even
  though the running launchd watcher repairs after every scan; mid-loop that pass held the
  session start until the hook was cancelled. The hook now repairs only when the watcher is
  down or stages an older version.
- `_fix_stale_wedge` now refuses a name that is not wedge-shaped instead of crashing on a
  `None` regex match (a latent Pyright `reportOptionalMemberAccess`).

## [2.6.1] — 2026-12-12 — plan-airtight: paid-subagents authority row

### Added

- **plan-airtight template: a `Paid subagents` authority-matrix row.** Format
  `paid-subagents: allowed [model: M] [calls: N] — source-session: <sid> — "<user's verbatim words>"`,
  included only when the user asked for paid agents while planning. A cap is optional; `calls: N`
  is an estimated minimum that the arming tool buffers. free-agents 0.81.0's
  `fa_paid_grant.py --plan` reads the row, proves the quote in the named session's transcript
  and grants the executing session only — no global `route agent paid` switch.

## [2.6.0] — 2026-12-12 — dependency floor: door kit vendored, hook routed through lp-door, floors declared (python 3.9 / shell 3.2)

### Added — dependency floor (floor-rollout plan, Task 7 instance for lasting-plans)

- **Door kit vendored** (`lib/door/` via `door-kit vendor`; drift-gated by `bin/door-kit check`,
  which rtc-ship now runs as a ship gate). On an untouched Mac — no Command Line Tools, so
  `/usr/bin/python3` is only Apple's installer shim — a door prints ONE reason naming the
  root-free route instead of crashing or opening an install dialog.
- **The SessionStart hook routes through `bin/lp-door --hook`** — the old
  `python3 … 2>/dev/null || true` command was the audit's SILENT finding: it hid every failure,
  including a missing Python. Hook mode now prints the reason once per session on stdout and
  exits 0; a non-interactive door never downloads anything.
- **CLI door split**: `bin/lasting-plans` is now the sh door wrapper; the Python entry moved to
  `bin/lasting-plans.py` (test CLI call sites updated to the `.py` entry). Interactive mode
  offers the private uv-fetched Python once per session on a TTY only; a previously fetched
  Python is rediscovered via `uv python find` (local lookup, never a download).
- **Floors declared** in `rtc-ship.json`: `python_floor` 3.9, `shell_floor` 3.2, with
  `tests/test_doors.sh` (floor-sandbox probes asserting every door WORKS/REASON at the base
  floor) as the floor test command. Gate receipt: suite 254/254, door-kit check pass, python
  floor pass, shell floor (bash 3.2) pass.
- **Portable carries the kit**: `scripts/lasting-plans` (wrapper, `$ROOT/bin/` →
  `$ROOT/scripts/` transform), `scripts/lasting-plans.py`, `scripts/lp-door`, `lib/door/*`;
  hooks.json's `bin/lp-door` reference is rewritten to `scripts/lp-door`. Executable bits
  follow the host file.
- Tests: `tests/test_doors.sh` RED first (cli CRASH, hook CRASH 127 before the wrappers);
  `tests/test_hooks_door.py` pins the door-routed hook command and runs it under
  `PATH=/usr/bin:/bin DEVELOPER_DIR=/nonexistent` (old command fails there; door-routed one
  exits 0 with one reason); `test_portable.py` pins the new transform/verbatim split.
- README gains "Requirements and floor".

## [2.5.0] — 2026-12-10 — obs 0160/0176/0178/0182/0184: receipts-and-gates reference (shared-state re-verify, gates in step list, symptom-first red tests, target-vs-moves, 3-verdict landing gates)

### Added — `references/receipts-and-gates.md` in plan-airtight (SKILL.md is at its 1500-word cap, so the body only links it)

- obs 0160: shared-state receipts decay — every step changing shared state gets a closing re-verification at end of run (report the end-of-run reading, fail on drift); exact-byte return to a pre-task snapshot size means re-measure (possible stale-copy overwrite); never quote a commit SHA without re-reading HEAD in the same turn.
- obs 0176: when a plan publishes per task, every pre-publish gate must be a numbered checkbox inside the task, immediately before the publish receipt; adversarial line added in-body: "a review promised in the header but absent from the task steps".
- obs 0178: with a suspected/unknown cause, the red test is prescribed from the REPORTED SYMPTOM (exact numbers/state), reproduced on real state before the fix; hypothesis-derived tests only as additions after confirmation.
- obs 0182: numeric acceptance targets are checked against the permitted moves (one measured dry run); if unreachable, the plan states the precedence ("constraint X beats target Y; report the residual").
- obs 0184: landing gates verify the ref exists (`git rev-parse --verify -q`), test landing by CONTENT (`git cherry` / patch-id / tree equality) where the ship tool squashes, and print three verdicts MERGED / PENDING / NO-SUCH-REF — never a two-valued `&& ||` gate.
- Tests: `tests/test_plan_airtight_receipts.py` (3 pins: reference sections + key phrases, SKILL link + budget, genericity). Suite: pytest 251/251 (baseline 248 + 3 new). SKILL.md body trimmed to 1487/1500 to stay in budget.

## [2.4.0] — 2026-12-08 — graceful degradation and the dependency floor

- **plan-airtight baseline practice #5 — graceful degradation and the dependency floor.** Applies
  when a plan adds or changes a dependency, an interpreter/runtime requirement, or an optional
  feature: state the floor; lazy imports in a best-to-minimal chain whose last layer is visible; one
  test per layer hiding the layers above it; run the suite ON the floor (rtc-ship `python_floor` /
  `shell_floor`) before claiming it; a root-free install route first; a fallback never hides a real
  bug. SKILL.md's baseline topic list names it (word-neutral: the body stays at 1500 words).
- New `skills/plan-airtight/references/dependency-floor.md`: the base floor (macOS alone — bash 3.2,
  zsh, perl, jq, curl; no python3/git, which are Command Line Tools shims) and the CLT floor (Python
  3.9); macOS current + 2 previous; the inventory of what our plugins call; a no-admin install chain
  (uv · pixi · mise + the Claude native installer) where every edge passed a floor-lab run on macOS
  AND Linux as a non-admin / no-sudo user with every installed file under `$HOME`; alternatives (micromamba, fnm) with their extra requirements; what a tool
  does when a dependency is missing; what a repo declares.
- Final review (2026-12-08): enforcement named by version (run-to-completion ≥ 1.12.0, check-code
  ≥ 0.7.0); a detection recipe for the CLT shims (`xcode-select -p`); the Linux floor's four extra
  tools; "shown once" and the reset defined; entry #5's floor wording, `--no-project`, and a narrow
  `ModuleNotFoundError` catch.
- New `tests/test_plan_airtight_floor.py`: entry #5 and its rules, every relative link in
  baseline-practices.md resolves (a removed or dangling policy link goes RED), the policy's six
  sections, the SKILL.md topic.

## [2.3.0] — 2026-12-07 — delegated and parallel steps, in any shape, made safe

- **plan-airtight item 11: delegated and parallel work** (user, 2026-12-07). A plan may hand any
  step to another agent — a subagent, another session, a free or local model lane, a stateless
  dispatch — and may run them in parallel; the layer does not limit the shape, it requires the
  precautions. Per delegated step the plan names who does it (resolved when the step starts, never
  copied from the plan), what it may touch (an isolation pattern), how it rejoins (integrator,
  order, merge, gate after each merge) and how it is checked (rerun + discriminant; a delegate's
  "done" is a claim). Shared runtime gets one owner or a per-agent scratch instance.
- New `references/delegated-execution.md`: five isolation patterns, each with when / precautions /
  DETECT — one writer at a time, a worktree and branch per agent, file-ownership lanes in one tree,
  read-only delegates, stacked work — plus shared runtime and rejoin/check rules.
- The plan template gains a "Delegated and parallel steps" table; final delivery (item 8) asks which
  agent did each delegated step and how it was checked; the description triggers on plans that
  delegate or parallelise.
- `tests/test_plan_airtight_delegation.py` pins all three surfaces, that the text never turns into a
  ban on parallel work, and that the reference stays generic for other users.
- An out-of-family review (StepFun Step 5 Preview) found gaps, now closed: delegates push only their
  own branch and each rejoin is a `git merge --no-ff` (a fast-forward could hide a skipped gate); a
  shared runtime's owner covers concurrent use too (a test database parallel runs write); a
  read-only delegate's "no issues" counts only after it caught a planted positive; pattern A's
  check ignores untracked files and says what to do when it fires; a dead delegate's processes and
  locks pass to the integrator. The native-execution rule now says it picks the driver only, so it
  no longer reads as a ban on item-11 delegation, and the template's final review asks item 8's
  delegation question.
- SKILL.md stays at its 1500-word budget (item 11 had pushed it to 1677): item 11 is now a short
  pointer, the end-of-life procedure moved verbatim to `references/plan-end-of-life.md`, and a test
  pins the budget, because check-code's hook warns only once per session.

## [2.2.1] — 2026-12-05 — item 10 applies to every plan

- **plan-airtight: the inversion pass (item 10) applies even when the rest of the layer is skipped**
  (user, 2026-12-05). "None of these?" now says *apply item 10 alone*; "When NOT to use" and the
  description say item 10 still applies to self-executed, repo-local plans. Delivered as skill text
  only: a blocking plan-Write hook was considered and rejected (blocking hooks are reserved for
  emergency stops of known bad outcomes).
- `tests/test_plan_airtight_inversion.py` pins the three sentences. Skill body stays at the
  1500-word budget.

## [2.2.0] — 2026-12-05 — plan-airtight runs a mandatory inversion pass

- **plan-airtight: mandatory inversion pass (layer item 10)** (user, 2026-12-05). Once the tasks
  are drafted, the plan writer runs a premortem: assume the plan *certainly failed* a week after
  execution and write down why. Each credible cause becomes one line of a **🚫 Do-not list** —
  **DON'T** <precise action> → **INSTEAD** <positive action> → **DETECT** <receipt/test/guard> →
  **AT** <task/step> — repeated inside the task it names. The plan's definition of done is inverted
  too: a **false success** line names what would look complete while the goal is unmet.
- The shape is evidence-based (`references/inversion-evidence.md`): certain-failure framing
  (Mitchell, Russo & Pennington 1989; Veinott, Klein & Wiggins 2010); every cause converted into a
  check because self-written pessimistic scenarios get discounted (Newby-Clark et al. 2000); every
  prohibition paired with its positive alternative because bare negations are what LLM executors
  follow worst (Jang et al. 2022; Truong et al. 2026; Anthropic prompting guidance).
- Template: new `🚫 Do-not list` section after the adversarial review, a per-task `🚫 Do-not (here)`
  hook, and a final-delivery question "did every Do-not line's DETECT run, and if one fired, was that
  phase stopped and fixed?" (also in SKILL item 8). Description advertises the pass. Wording
  tightened after an out-of-family review (Mistral Large 4; 6 of 7 findings applied).
- `tests/test_plan_airtight_inversion.py` pins item 10's four labels, certain-failure framing,
  at-the-step repetition and false-success clause, the template section's position and labels, and
  that the evidence file never presents the popular "30%" figure as anything but Klein's summary.

## [2.1.1] — 2026-12-02 — fix

- **`__version__` is derived from `VERSION` at import** (`lib/lasting_plans/__init__.py`), in every
  layout: the repo, `portable/`, and the watcher's staged copy (`scheduler.stage_code` writes
  `<dest>/VERSION` beside `<dest>/lib/`). It was an rtc-undeclared version surface that
  `rtc-ship.sh --bump-versions` never touched; hand bumps drifted at 2.0.6 and 2.0.7.
- `scripts/build-portable.py` is executable again (it is run by its own path).
- CHANGELOG: an empty duplicate `## [1.2.2]` heading removed.
- Tests: `test_version_consistency.py` checks the IMPORTED version (repo and `portable/`), refuses a
  literal version in `__init__.py`, and refuses duplicate CHANGELOG headings; `test_engine.py`'s
  stage test now imports the STAGED copy and checks its version.

## [2.1.0] — 2026-12-02 — plan-airtight integrates playbooks by default

- **plan-airtight: playbook integration is a standard layer item (9)**, so the user no longer has to
  ask for it on every plan (user, 2026-12-02). The plan writer lists the playbooks the user's
  instructions point to, reads only their headers and scope, and applies one only when its scope
  matches work the plan actually does; mandatory ones (e.g. milestone QC) always apply. Steps are
  folded into the tasks they shape, cited by path, never pasted in wholesale. A remediation playbook's
  rules for NEW work apply to new work — never as a licence to retrofit existing code (found debt
  becomes a follow-up). HISTORICAL playbooks defer to their canonical source; zero applied is valid.
- **Built-in baseline for users without playbooks:** `references/baseline-practices.md` ships the
  generic essence of four practices — milestone QC (independent test-proof review, mutations shown
  RED, declared ≠ delivered), branches/checkpoints/work preservation, portability, right-sized new
  tests. Same fit test; a user playbook on the same topic supersedes the baseline entry.
- The template gains a `📚 Playbooks applied` section (playbook → task(s) it shapes → rules).
- `tests/test_plan_airtight_playbooks.py` pins the fit test, the mandatory clause, the new-work and
  no-retrofit clauses and the zero-applied clause in SKILL.md item 9, and the template section;
  plus the baseline fallback and a no-owner-specific-references guard on the shipped baseline; mutation-checked (removing the zero-applied sentence, or planting a private path in the baseline, turns it red).

## [2.0.7] — 2026-11-30 — fix

- **plan-airtight: a gate that needs separate user permission is ONE question, then STOP**
  (task-observer observation 0170). A coordinator obeyed "R2–R4 await the user's go" by printing
  that line on a 30-minute check-in for 12 hours; the gate was right, but reported-never-asked it
  read as a stall. The authority-matrix item in `SKILL.md` and the template's authority-matrix
  section now say: ask ONE question (AskUserQuestion when interactive) naming the gate, the
  evidence its prerequisites are met and the options — then STOP; never a recurring check-in.
- `tests/test_plan_airtight_gate.py` pins the rule verbatim inside each authority-matrix section.
  An out-of-family milestone review proposed 8 mutations a phrase test let through (negation,
  dropped AskUserQuestion/gate/evidence/options, "STOP unless…", "Always restate", the block moved
  out of the section); all 8 now fail the test.

## [2.0.6] — 2026-11-30 — fix

- fix: `complete` no longer writes a second `**Status:**` line next to one in the first 40 lines
  (the window `status_of()` reads; a Status line further down is not seen, as before). When it sat below
  the H1 (the usual plan layout), the H1-insert branch fired first and the old line survived, so
  a completed plan carried both `completed` and its old value (reproduced on 2.0.5, 2026-11-30).
  It now looks in the same 40-line window `status_of()` reads: an existing line is replaced,
  and one is inserted under the H1 only when none exists.
  `test_complete_replaces_an_existing_status_line_never_adds_a_second` was red on the old code.
- fix: `Library.resolve` accepts an absolute path ref — `~` and `file://` forms are
  expanded, realpath'd, and matched against each document's absolute archive and source
  paths before the id-prefix/substring fallbacks (engine.py).
  - A plan header's own closing step (`lasting-plans complete "~/.claude/plans/<file>"`)
    matches again; the miss recurred 2026-11-29 (2nd occurrence in 4 days).
  - Same-basename documents stay ambiguous on bare names; the absolute path
    disambiguates by itself, never by guessing. Non-matching paths still return empty
    (the CLI exits 3).
  - Tests: abs / ~ / file:// / archive-abs forms, same-basename disambiguation,
    non-matching paths, CLI dry-run + complete + exit 3. Full suite 213 passed;
    portable/ rebuilt via scripts/build-portable.py.

## [2.0.5] — 2026-11-16 — fix

- `library.resolve_rev`: an in-range numeric selector keeps meaning revision N, but a
  sha prefix now resolves even when it is all digits (out-of-range) and a prefix matching
  several revisions errors as ambiguous instead of silently picking the first.
  Regression tests added; the `test_put_back_restores_metadata` mtime tolerance widened
  (timing flake, waypoint lasting-plans-test-put-back).

## [2.0.4] — 2026-11-16 — chore

- `gitrepo.ensure_repo` drops the unused `role` parameter (Pyright advisory recorded
  2026-11-15); the single caller updated.

## [2.0.3] — 2026-11-16 — hotfix: live-migration robustness (rehearsed on a full copy of live state)

- `move_path`: paths not in HEAD (untracked/staged-new wedge copies) move via
  os.rename+add instead of `git mv` ("not under version control"); stale `.lp-case-tmp`
  temps from crashed runs are removed first (git rm when tracked).
- `commit_staged_paths`: no index_case mapping (it collapsed rename pairs); the dirty
  check only fails on staged leftovers — unstaged deletions of moved-away paths are
  committed by the next pass.
- `commit_paths` keeps its index_case mapping (wrong-case commits) — a refactor had
  briefly removed it.
- `migrate._step_relocate` maps the rescue subdir prefix through `archive_rel_for`
  (backup never mirrors it) and only `git add`s paths that exist in the archive.
- doctor's "archive documents present" carries the missing list as a real list
  (comma-containing filenames no longer split); new `stale_wedge` repair kind repoints
  sidecars from `(N).md`/`.lp-case-tmp` junk to the tracked base and git-rms the copy.

## [2.0.2] — 2026-11-15 — hotfix

- `gitrepo.move_path` no longer calls `git mv` for paths not in HEAD (staged-new or
  untracked wedge copies): those move via os.rename + add. The live migration's
  canonical re-case hit 'not under version control' on an untracked `_playbooks/… (2).md`.
  Regression test: test_move_path_staged_but_never_committed (mutation-checked).

## [2.0.1] — 2026-11-15 — hotfix

- `gitrepo.commit_paths` no longer fatals on staged-deleted paths (gone from index AND
  disk): they are skipped for `git add` but kept in the `commit --only` pathspec, so the
  deletion still commits. This unblocked the live 2.0.0 migration wedge (a playbook doc
  staged-deleted by 1.3.0). Regression test: test_commit_paths_skips_add_for_staged_deleted_paths.

## [2.0.0] — 2026-11-15 — BREAKING layout change + self-healing

**BREAKING:** one archive instead of two. `~/Claude-plans` now mirrors the source layout
exactly; `type` (plan/playbook) is a sidecar label, not a location. On upgrade, the watcher
or session hook migrates automatically (`lasting-plans repair` runs it now): both archives'
history is merged into `~/Claude-plans`, every document moves to its source path, and
`~/Claude-playbooks` becomes a symlink to `~/Claude-plans/_PLAYBOOKS` (the old folder is
moved, never deleted, under `~/.local/state/lasting-plans/retired-archives/`). Config keys
`plans_root`/`playbooks_root`/`remotes.plan` resolve read-compatibly to `archive_root`/
`retired_archives`/`remote`; the migration writes the new keys (`layout: 2`). The GitHub
repos are untouched. `remote` commands drop the `plan|playbook` kind (still accepted,
ignored).

- **Background auto-repair** on every watcher/hook pass: fixers for every foreseeable
  failure class (migration, uncommitted, no-identity, archive-missing with
  restore/restore-unless-trashed/honor policies and Trash checks, corrupt sidecars,
  type mismatches, empty folders, watcher down). The SessionStart banner speaks only when
  auto-repair could not fix something (after `alert_min_attempts`/`alert_after_hours`) or
  for emergencies — routine pending items no longer put tasks on your plate. Opt out in the
  menu (`behaviour`) or `settings set auto_repair off`.
- **Case-safe Git**: case-only renames are single `R` commits everywhere (`gitrepo.index_case`,
  `move_path`, `commit_staged_paths`); the 1.x `_PLAYBOOKS`/`_playbooks` wedge bug is fixed.
- **Completion + sorting**: canonical in-file `**Status:**` signal (+ plan-airtight plans
  carry it and end with `lasting-plans complete "<plan>"`); `lasting-plans complete` moves a
  plan to `_ARCHIVED/` now; automatic sort moves completed plans to `_ARCHIVED/`, playbooks
  to `_PLAYBOOKS/`, HISTORICAL playbooks to `_ARCHIVED/` — moves only, committed as renames,
  sticky user overrides honored.
- **Cleanup protection**: top-level plans at risk of Claude Code's 30-day sweep are moved to
  `_SAVED-FROM-CLEANUP/` before it deletes them (dates/colour labels kept — verified), and
  anything it already took is put back from the archive (committed as a move, metadata
  re-applied). The backup never mirrors the rescue folder. `cleanup_protection`
  (before/after/off), `complete_quiet_days`, `alert_after_hours`, `alert_min_attempts`,
  `archive_deletions`, `auto_sort`, `auto_repair` settings; `behaviour` menu.
- New `repair [--dry-run] [--json]` command (exit 5 when something remains); `doctor` shows an
  auto-repair section; `status` counts recent auto-fixes. `migrate` (source-repo import) is
  unchanged.
## [1.3.1] — 2026-11-15

### Added — Phase 5 Wave C: committed portable package (COORDINATION C1/C2)

- New `scripts/build-portable.py` (from the reviewed pilot pattern) generates the committed
  `portable/` package: same-name manifest, VERSION surface, the skill, the SessionStart hook,
  the CLI at `scripts/lasting-plans` (moved from `bin/`), and the 14-module
  `lib/lasting_plans/` closure at the portable ROOT — both the CLI and the hook resolve it as
  `dirname(HERE)/lib`, which is one level up from `scripts/` and `hooks/` alike, so the
  verbatim copies work unchanged. Emits `portable/PORTABLE-BUILD.json`
  (haiggoh-portable-build/1) and a deterministic dist zip.
- `tests/test_portable.py` pins freshness, same-name manifest, no `bin/`, the host->portable
  set (byte-identical), closure, C2 schema, deterministic zip, and a functional check that
  the portable CLI lists its full subcommand tree from the portable root.

## [1.3.0] — 2026-11-14

### Added — `plan-airtight`, the execution-safety layer for handed-off plans

- New skill `skills/plan-airtight` (+ `references/plan-template.md`): hardens a plan — a NEW one
  before handoff, or an EXISTING one — that will be executed by a different executor, crosses
  permission boundaries (publish/merge/tag/release/deploy/spend), or touches shared or live state.
  Adds the authority matrix, a forced Phase 0 preflight, receipts with a known-bad discriminant,
  side-effect classification, and an adversarial review. Ported from run-to-completion's
  `writing-execution-plans` (waypoint run-to-completion-rename; user decision 2026-11-13: name =
  plan-airtight, home = lasting-plans); the rtc copy is removed in run-to-completion 1.6.0.
- plugin.json description widened to the user-approved text ("plans that last — kept safe AND made
  dependable"); the same text lands in get-haiggoh's marketplace.json + approved-descriptions
  record, and the catalog's adds count moves to 2 skills.

## [1.2.2] — 2026-10-31

### Changed — description rewritten to current capabilities (rtc-1.0.0 plan, Part B2)

- plugin.json description set to the user-approved text
  (2026-10-31-approved-plugin-descriptions.json); identical text lands in the
  get-haiggoh catalog in the same rollout. Version 1.2.1 → 1.2.2.

## [1.2.1] — 2026-10-31

### Changed — About-mark alignment (emoji branding rollout, Task 13)

- The GitHub About mark is 📜; the code's `PREFIX` used 🗂️. `PREFIX` is now
  `📜 Lasting Plans`, which brands every user-facing emit at once: the SessionStart
  hook's systemMessage (actionable notes only — silent-on-success stays silent), all
  CLI `PREFIX: …` lines, the `status` banner, and the `--help` description. README h1
  and plugin.json description carry 📜; SKILL.md gained the standard ≤3-line
  `## Branding (📜)` invocation-attribution section.
- Tests: new tests/test_branding.py pins `PREFIX == "📜 Lasting Plans"` exactly, the
  `--help` banner (📜 present, 🗂️ gone), and the `status` first line. RED→GREEN,
  mutation-checked. R1: no fleet consumer parses the old glyph.
- Version 1.2.0 → 1.2.1 (plugin.json, lib __version__, VERSION, CHANGELOG, ROADMAP).

## [1.2.0] — 2026-10-03

A `shortcuts` file at the plugin root declares `lasting-plans`, so `get-haiggoh` (0.8.0 or
later) can put it on your own shell `PATH` through a version-independent shim.

## [1.1.0] — 2026-10-02

Post-1.0 features: saved searches, duplicate detection, manual backup destination.

- **Saved searches:** `search-save`, `search-list`, `search-run`, `search-rm` — save named
  searches with full query parameters (regex, history, type, labels) for instant reuse.
- **Duplicate detection:** `duplicates [--threshold N] [--exact-only]` finds exact SHA256
  duplicates and near-duplicates via Jaccard similarity on token sets. Supports threshold
  tuning and exact-only mode.
- **Manual backup destination:** `backup <path> [--kind plan|playbook]` mirrors archive(s)
  to a local folder (external drive, etc.) without Git — copies files and sidecars directly.
- **Skill update:** documents `search-save/run/list/rm`, `duplicates`, `backup` commands.
- **Tests:** 2 new tests covering saved search CRUD and duplicate detection CLI.

## [1.0.0] — 2026-10-02

Qualification/migration (Phase 9).

- **Migration path:** `lasting-plans migrate [--apply]` detects existing Git repo in Claude's
  plans folder, performs read-only audit of all files, and imports missing files on `--apply`.
  Never deletes or rewrites history.
- **Disaster recovery drill:** `lasting-plans disaster-drill` tests Git history checkout,
  metadata-aware restore, and Finder tag preservation.
- **Privacy/secrets audit:** `lasting-plans privacy-audit` scans archives for potential
  API keys, tokens, passwords, and private keys using regex patterns.
- **Skill update:** documents `migrate`, `disaster-drill`, and `privacy-audit` commands.
- **Tests:** 7 new tests covering migration detection, import of missing files, CLI dry-run,
  disaster drill, and privacy audit.
- **Cross-platform readiness:** local-only forever, no account/network required for core
  functionality; optional private remotes tested.

## [0.5.0] — 2026-10-02

Reverse import and recovery (Phase 8).

- **Reverse import:** `lasting-plans import <ref> [--dry-run] [--force-playbook]` copies a document
  from archive back to the source folder (`~/.claude/plans`). Opt-in only — never automatic.
- **Playbook protection:** playbooks in `Claude-playbooks` require explicit `--force-playbook` to
  import; plans import by default. Source copy never overwritten without confirmation.
- **Divergence detection:** `--dry-run` previews destination and detects if source has diverged
  from last imported hash (conflict = source edited externally since last scan).
- **Sidecar update:** successful import updates `last_import_sha256` and `source_relpath` in sidecar,
  commits if Git identity configured.
- **Skill update:** documents `import` command.
- **Tests:** 5 new tests in `test_engine.py` covering preview, conflict detection, playbook flag,
  CLI dry-run, and full import with apply.

## [0.4.0] — 2026-10-02

Waypoints integration.

- **Waypoints integration:** read `waypoints list --json` and `waypoints archive list --json`
  via documented public CLI (contract 3 / 1), find explicit path/ID links in document
  title/summary/detail, surface `[linked]` badge with status indicator.
- **CLI commands:** `waypoints status` (diagnostics: live/archive counts, contracts, checkout),
  `waypoints links` (list all documents with waypoint links, `--json` for machine output).
- **Status dashboard:** includes waypoints integration line with live/archive counts and contracts.
- **Show command:** displays `[linked ✓]` for done waypoints, `[linked ⏳]` for waiting, `[linked]`
  for open, with title preview.
- **Skill update:** documents `waypoints status` and `waypoints links` commands.
- **Tests:** 8 new tests in `tests/test_waypoints.py` covering diagnostics, loading, link extraction,
  status/badge formatting.
- **Version consistency:** `VERSION` file and `docs/ROADMAP.md` added; all four version sources
  (plugin.json, CHANGELOG, ROADMAP, VERSION) now agree and are validated by test.

## [0.3.0] — 2026-09-29

Library usability.

- **Revisions:** `show --rev` and `diff REV_A [REV_B]` take `N` (1 = first imported text),
  `-N`, `first`, `latest`, `@YYYY-MM-DD` or a sha. Only text-changing commits count, so
  moves, tag and label changes, and empty scans don't. `history` numbers each content
  revision.
- **Historical search:** `search --history` finds text in any committed revision (case
  insensitive), and marks hits that exist *only* in older revisions.
- **Dates kept apart:** `show` reports created (with its provenance), first seen, and last
  content edit separately, plus the update count and updates per 30 days. A commit date is
  never used as a creation date.
- **Grouping:** `list --group-by month|year|day` groups by creation date, with an
  `unknown` bucket last.
- **Labels:** `label <ref> --add/--remove` for your own topic labels (validated, portable,
  stored in the sidecar), `label` lists them with counts, and `list --label` filters.
- `search` gains `--offset` for paging.

## 0.2.0 — 2026-09-29

- **Optional private remote per archive** (`lasting-plans remote …`): `create-github`
  makes a PRIVATE repo via `gh`, `set` takes any Git URL after a privacy check (a public
  GitHub repo is refused), and `push`, `status [--verify]`, `off` and `clone` do the rest.
  A push counts only once the remote's tip is read back and matches. Rejected, failed and
  offline pushes stay `pending remote` and make `status` exit 5. Nothing is ever forced.
  Auto push after each committing scan is the default once a remote is set.
  `remote clone` restores an archive on a new machine and re-applies dates and tags.
- **Folder tags:** Finder tags on source folders are mirrored onto the archive folders,
  recorded in `.lasting-plans/folders.json` (additive), and restored by `clone`.
- **Tool resolution guard:** system tools are run by absolute path from one module
  (`tools.py`), and a test fails the build if any other module runs one by bare name.
  `doctor` notes when your PATH shadows a system tool, such as pipx's `xattr`.

## 0.1.2 — 2026-09-29

- `recover-dates` now also repairs documents that 0.1.0 had already recorded with the
  1984-01-24 no-date placeholder, giving them their last modification as an upper bound.
  Search for them with `--since 1984-01-23 --until 1984-01-26`.
- `scheduler install` now writes the staged-code version stamp itself, so a manual
  re-install no longer leaves it reporting the old version.

## 0.1.1 — 2026-09-29

Fixes from the first run against a real plans folder (199 documents).

- **Classifier:** *playbook* / *handbook* now count only as the leading or trailing word of
  the filename or H1. "…plan and playbook preservation…" was being filed as a playbook.
  *Workflow* is a new trigger word, in noun position only (`Workflow — …`, `… Release
  Workflow`), like *manual*. A folder named `playbooks`, `handbooks` or `workflows`
  (`_PLAYBOOKS/`) now decides on its own.
- **`reclassify`:** a rule change never moves documents on its own. `doctor` lists the ones
  the current rule would file differently, and `lasting-plans reclassify <ref>
  plan|playbook` moves one between the archives, one commit in each, keeping its id.
- **`recover-dates`:** repairs creation and modification dates after a *documented* loss
  (a backup that stored no birth times). You give it the window the wrong dates fell in,
  and it takes the strongest evidence available: backup-verified mtimes, a labelled date
  in the text, the H1, the file name, or an upper bound from the last edit. It only moves
  dates earlier, is a dry run unless `--apply --reason`, and records the evidence.
  Recovered dates are never overwritten by later scans.
- The 1984-01-24 no-creation-date placeholder is recorded as `unknown`, not as a date.

## 0.1.0 — 2026-09-28

First release.

- The preservation engine copies plans from Claude Code's plans folder into two local Git
  archives, `~/Claude-plans` and `~/Claude-playbooks`.
  - Each document gets a stable id and a sidecar with hashes, dates plus their provenance,
    and Finder tags.
  - A source copy disappearing never deletes anything.
  - A hand-edited archive copy is never overwritten; the source version is saved next to
    it.
  - Moves between subfolders are followed.
  - Only the document's own paths are ever staged.
  - Symlinks and escapes out of the source root are ignored.
  - A file that is still being written waits for the next scan.
- Metadata: creation and modification times and Finder tags are captured and applied to
  the archive copy. Tag writes are additive. `meta` records dates from better sources,
  such as old backups.
- Watch-folder LaunchAgent (macOS): kqueue watches on every directory react when a file
  enters, leaves or moves, and a catch-up scan runs every 15 minutes. It runs from a
  stable copy of the code, not the plugin cache.
- The first session after install creates the archives, imports and installs the
  watcher. Opt out with `scheduler uninstall`.
- CLI: status, sync, list, search (full text), show, history, diff, meta, doctor,
  settings, scheduler, watch and setup. Every command takes `--json`. On a TTY, a flat
  menu runs the same commands.
- A skill routes plan questions to the CLI.
