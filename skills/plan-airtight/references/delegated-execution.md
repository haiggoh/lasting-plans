# Delegated and parallel steps — isolation patterns (item 11)

A plan may delegate any step to another agent — a subagent, another interactive or headless session,
a free or local model lane, a stateless dispatch — and may run delegates in parallel. Nothing here
limits that; it lists the precautions that make each shape safe. Pick one pattern per delegated step
(different steps may use different patterns), write it in the template's delegated-steps table, and
repeat its DETECT in that step's receipt.

The **integrator** is the agent that owns the integration branch: it starts delegates, merges their
work, resolves conflicts, runs the gate and writes the close-out. It is usually the plan's executor.

## A. One writer at a time

**When:** steps that touch overlapping files, or a small batch where parallelism buys little.
**Precautions:** one delegate works in the integration worktree; the next starts only after the
integrator reviewed the previous diff and reran its tests.
**DETECT:** `git status --porcelain` is empty before each launch; `git log <before>..HEAD` shows one
delegate's commits per reviewed batch.

## B. A worktree and branch per agent

**When:** independent tasks that can genuinely run at the same time (fan-out / fan-in).
**Precautions:** each delegate gets `git worktree add -b <integration>-<task> <path> <integration>`
from the integration branch's current commit; each worktree builds its own environment (virtualenv,
`node_modules`, build dirs) — a linked environment runs another checkout's code; each delegate
pushes or hands back its branch; the integrator merges branches in the planned order, resolves any
conflict itself, and runs the gate after every merge. Shared runtime per the section below.
**DETECT:** every delegate branch is an ancestor of the integration branch after rejoin
(`git merge-base --is-ancestor <task-branch> <integration>`); a green gate after each merge, not only
after the last.

## C. File-ownership lanes in one tree

**When:** parallel delegates in one checkout whose work splits cleanly by path (docs vs tests vs one
module).
**Precautions:** the plan lists each lane as disjoint path globs; each delegate stages and commits by
path inside its lane only; files every lane would touch — changelog, version files, lockfiles,
generated or pinned artifacts — belong to the integrator, who edits or regenerates them after the
lanes finish. Commits are made one at a time (a shared index is one lock).
**DETECT:** per delegate, `git diff --name-only <before>..<its last commit>` lies inside its globs;
an out-of-lane path is reverted and the step rerun, never kept because it "looks fine".

## D. Read-only delegates

**When:** review, QC, extraction, classification, drafting a text the integrator applies.
**Precautions:** the delegate gets its inputs passed in (a stateless dispatch cannot read the disk)
and returns a report; it writes nothing to the tree. Payloads carry only what the task needs — never
process argument lists, environment dumps, keys or local config.
**DETECT:** the tree is unchanged after the call (`git status --porcelain` before = after); the
payload file passes a secret scan before it is sent.

## E. Stacked work

**When:** task B builds on task A's unfinished branch.
**Precautions:** B branches from A's branch; A rejoins first; if A moves after B started, merge A into
B (never rebase B once it is pushed); B's gate runs after that merge.
**DETECT:** A's tip is an ancestor of B before B rejoins; B's gate ran on the merged state.

## Shared runtime

Ports, servers, inference endpoints, caches, lock files and databases are shared state even when
the trees are isolated. Give each one either **one named owner** (the only agent that starts, stops
or reconfigures it) or a **per-agent scratch instance** (its own port, temp cache dir, temp home).
Never stop or restart a runtime another agent — or the integrator's own session — is using; stop
only what you started, by its own id or port.
**DETECT:** the plan's delegated-steps table names the owner or scratch instance per runtime; the
close-out lists every process started and confirms each was stopped by its own id.

## Rejoining and checking

- **Who:** route and model are resolved when the step starts (from the tool that owns the roster),
  never copied from the plan; the integrator announces them before launching.
- **Brief:** self-contained — a delegate inherits none of the writer's rules, memory or chat. It
  carries the task text, the global constraints, the test command, the lane or worktree it may touch,
  and "stop and report instead of guessing".
- **Check:** the integrator reruns the delegate's tests and discriminant itself and opens every line
  the delegate claims to have changed; a delegate's "done", root cause or green run is a claim until
  reproduced. Code written by a delegate gets at least one delivery-shaped check by a different
  agent.
- **Attribution:** each delegate's commits carry its own co-author line; the close-out lists which
  agent did which step (or "done by the integrator: <reason>").
- **Fallback:** a failed route falls back to another route before a costlier one (for example a
  stateless dispatch → a session); a delegate killed mid-run is finished by the integrator, not
  silently relaunched in parallel with a half-applied state.
