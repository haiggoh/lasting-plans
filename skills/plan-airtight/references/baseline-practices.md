# Baseline practices — what a plan gets when the user has no playbook for it

Generic essence of practices that proved their worth in real plans. Apply an entry only where its
scope fits the plan's work (same fit test as layer item 9). A user playbook on the same topic
supersedes the entry here — cite the playbook, not this file. Never widen scope to retrofit existing
code to these practices; found debt becomes a recorded follow-up.

## 1. Milestone quality control — prove the requirement, not the green

Scope: any plan that writes code with tests.

- Name 3–6 milestones: after each task that introduces a core contract or a behaviour a user would
  notice if wrong, and always before shipping. For each, copy the requirements under review and
  list the test files.
- At each milestone an INDEPENDENT reviewer checks the tests — a different model family when one is
  available, otherwise a fresh-context review that did not write the code. Its only question: does
  each test prove its requirement? Per requirement: the proving assertion (or UNPROVEN); the
  smallest code mutation that breaks the requirement yet leaves the suite green; whether the fixture
  contains the shape the requirement is about; outcome vs proxy (a mock call, exit 0).
- **Declared is not delivered.** "Source contains X", "the widget exists", "the function was
  called" prove nothing a user sees. Each user-visible requirement needs ≥1 delivery-shaped assertion:
  the rendered or computed effect, bytes on disk, the argv actually run. A selector, matcher or route
  is proven only by matching ≥1 live target. ≥1 test per feature goes through the default entry point
  the user runs, not only injected test wiring. For UI, look at a screenshot of every changed screen.
- The executor applies every proposed mutation in isolation and shows it RED, then restores it (diff
  empty). A mutation that stays green is a real gap: strengthen the test first. Findings are
  hypotheses — verify each against the code before fixing or rebutting it. No next task with an open
  finding. Report skips explicitly; an unexpected skip is not a pass.
- A claimed root cause counts only with a probe that flips with that cause.

## 2. Branches, checkpoints and work preservation

Scope: any plan that edits a repository.

- One branch per independently mergeable objective, created before consequential edits; a separate
  worktree when the main checkout is shared state (other tooling resolves through it, other sessions
  use it). A new worktree starts from committed history — uncommitted work does not come along.
- Classify dirty and untracked paths before editing; never assume they belong to this task. Make
  others' uncommitted work recoverable (copy or commit) before touching it.
- Commit WIP checkpoints on the branch; push at each milestone so a crash loses only the tail. Stage
  by path, never everything; confirm the staged diff.

## 3. Portability of anything that installs elsewhere

Scope: a plan that adds or changes paths, config or install steps in software other people run.

- No path that encodes this machine: not the checkout location, not a home directory spelled out,
  not a versioned cache directory. Resolve paths from the program's own location, a documented
  setting, or a discovery helper; an environment override that is set but invalid fails loudly,
  never falls back silently.
- User data never lives inside a directory an upgrade replaces.

## 4. Right-sized new tests

Scope: a plan that adds tests to a suite run in parallel.

- Put new tests in focused, per-feature files. Before writing, estimate each planned file's run time
  (cases × the wait each cannot avoid: timeouts, polling, real processes, network). Split up front
  into themed files with a shared helper only when that estimate would make the file the slowest in
  a suite whose runner schedules whole files; otherwise write it normally.
- Tests never touch real user state: temporary directories and environment overrides for every
  path a test writes.

## 5. Graceful degradation and the dependency floor

Scope: a plan that adds or changes a dependency, an interpreter or runtime requirement, or an
optional feature.

- State the floor the work assumes — base (macOS alone: bash 3.2, zsh, perl, jq, curl) or CLT
  (the Command Line Tools: adds Python 3.9, git) — per [dependency-floor.md](dependency-floor.md).
- Import optional dependencies lazily, in a chain from best to minimal; the last layer is VISIBLE:
  one reason, shown once, naming a root-free install route first (brew only as an option).
- One test per layer, each hiding the layers above it (`sys.modules[name] = None` in Python; for
  a command, a PATH that lacks it: `env PATH=<dir without the tool>`).
- Run the suite ON the floor before claiming it, and keep its `EXIT:` line: through rtc-ship's
  `python_floor` / `shell_floor` gate when the repo has an `rtc-ship.json`; otherwise directly
  (`uv run --no-project --python 3.9 --with pytest pytest`, or the shell suite under a bash 3.2 —
  `/bin/bash` on macOS only; Linux's is 5.x). A floor never run is never declared.
- A fallback never hides a real bug: catch the missing dependency itself (`ModuleNotFoundError`
  whose `e.name` is that module; command not found), never every error — a broken module that IS
  installed must still fail loudly.
