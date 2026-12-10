# Receipts and gates — detail

The rules behind SKILL.md items 4, 5 and 7 for receipts that must survive contact with
shared state, gates that must not be skipped, and red tests that must be able to fail.

## Shared-state receipts decay

A receipt proves state at the moment it was taken; on state that other writers share, it
decays. For every step that changes SHARED state (files other sessions or tools write, git
history in a shared worktree), require a closing re-verification: re-run the same receipt
command at the END of the run, report that end-of-run reading, and fail the run on drift —
never quote the step-time receipt in the final report. An exact-byte return to a pre-task
snapshot size is a possible stale-copy overwrite (or a receipt that re-quoted its baseline):
re-measure, never re-quote. Git history is the same class: never quote a commit SHA as
current without re-reading HEAD in the same turn; unpushed local commits are the most
rewritable state there is.

## Gates belong in the step list, not the header

When a plan publishes more than once (a ship, merge or deploy per task), every gate the
plan requires before publishing — review, independent check, user look — must be a numbered
checkbox INSIDE each task, immediately before that task's publish receipt, with its own
receipt line. A header sentence does not count. Adversarial-review line to include: "a
review promised in the header but absent from the task steps".

## Symptom-first red tests

When a defect's cause is labelled suspected or unknown, prescribe the red test from the
REPORTED SYMPTOM — the user's exact numbers and state — and require the executor to reproduce
the symptom on real state before writing the fix. A test derived from the hypothesis is
allowed only as an addition, and only after the hypothesis is confirmed. A test that cannot
fail on unfixed code is not a receipt.

## Numeric targets vs permitted moves

Before fixing a numeric acceptance target, check it against the moves the plan permits —
one measured dry run of the allowed moves. If they cannot reach the target, either authorize
the move that can, or state the precedence in the plan ("constraint X beats target Y; report
the residual"). An acceptance number is a claim about what the permitted means can achieve.

## "Has X landed" gates

A landing gate must (1) verify the ref exists first (`git rev-parse --verify -q <ref>`),
exiting distinctly on absence; (2) test landing by CONTENT, not ancestry, wherever the
repo's ship tool squashes or rebases — `git cherry main <branch>` (all `-`), patch-id, or
tree equality of the branch tip against a main commit; (3) print three verdicts — MERGED /
PENDING / NO-SUCH-REF — never a two-valued `cmd && echo A || echo B`, which maps every
failure mode of `cmd` onto B.
