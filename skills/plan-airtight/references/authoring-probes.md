# Authoring-time probes — run the checks before handing the plan over

A plan can carry every section this layer asks for and still fail at its first command: the
sections were written as instructions for the executor while the author never ran them on the
plan itself. Measured: a plan written and cross-reviewed by two models named a command that was
not installed, a script path that did not exist, and lived untracked in the repository its
executor would branch from — so a worktree cut from HEAD did not even contain the plan. Each
was a one-command probe away. Rules below; each is cheap, and each ran zero times.

## Probe every named path and command

Before handoff, run `lasting-plans probe <plan> [--repo <target repo>]`. It checks that every
backticked path exists, that the first word of every backticked command is on PATH, and that
the plan and the files it hands over are committed (untracked or dirty = absent from a
worktree cut from HEAD). Exit 1 on any gap, and on an empty extraction. Fix each finding by
qualifying it — name the owning repository or the absolute location of a script that lives
outside the target repo, and write a subcommand with its CLI (`tool list`, not `list`) — or by
stating the absence in prose. Then label the probed facts *confirmed live* (item 1).

## A correction is a new claim

Disproving a claim is half the work. A reviewer who shows that `bin/x.sh` does not exist and
then writes "use the `x` command instead" has made a new, unprobed claim — measured exactly so:
the replacement did not exist either. Probe the replacement with the same check that refuted
the original before writing it into the plan.

## Trace reachability for every new state

Names and line numbers are the easy part; they were all correct in the measured plan. The miss
was control flow: a new notice state was designed into a function that the entry point only
calls when the state cannot occur. For each new state, output or branch the plan introduces,
write the call chain from the shipped entry point to the code that renders it (`entry → caller
→ function`, file:line each), and check every gate on that chain admits the state. Require at
least one test that drives the real entry point, not only the function.

## Integrate a review in place

A review round is integrated when every sentence it contradicts has been rewritten — not when
a new "corrections" section has been added above the old text. After integrating, grep the
plan for each superseded token (a wrong command, a dropped item's name) and rewrite or delete
every hit; history belongs in one dated line, never as surviving instructions. A plan that
carries both versions lets the executor follow either.

## Review by dry walk, and review the last version

A text-only review checks consistency; it does not run anything, so it shares the author's
blind spots. Brief reviewers to **walk the plan as its executor would, read-only**: run Phase 0's
discovery commands, `command -v` every tool, resolve every path in a fresh clone or a worktree
cut from HEAD, and trace the ship step to the script that performs it. A review covers only the
version it saw: any later change — including adding this hardening layer — needs its own
re-review before handoff.
