# Execution-plan template (the layer's sections)

Merge these sections into the plan produced by the base plan-writing skill: the system instructions
and authority matrix go at the top, Phase 0 before the first task, a receipt at the end of every task,
the adversarial review and final delivery at the end. Repeat phases only as the work needs.

## 🚨 System instructions for the executor — read first

- This plan is self-contained; do not depend on a previous chat. Revalidate live source and tool
  schemas before any mutation.
- Output exactly three strategy sentences before file edits; then the read-only preflight. Preserve
  dirty work and isolate authorized changes.
- Prefer the environment's native read/search/edit tools; use the shell for version control, tests and
  execution. Do not guess tool schemas, rewrite files from fragments, or ship placeholder code.
- Respect the authority matrix. Never infer a merge, release, global install or live-service permission
  from edit or branch permission.
- A phase requires real receipts; a failure means STOP, diagnose, fix, rerun. Show a known-bad isolated
  fixture failing and a good one passing where appropriate.
- No secrets in logs or receipts. Say "not tested" when a test cannot safely run.

## 📌 Context and objectives

**Project and verified source / discovery method:** …
**Current behaviour → required behaviour:** (entry-point and state matrix)
**Evidence and unknowns:** each item labelled live / dated / decision / unknown, with its probe.
**Hard constraints and non-goals:** architecture, cost/privacy/security, compatibility.
**Acceptance criteria:** observable outcomes; explicitly deferred items.

## 📚 Playbooks applied

One line per applied playbook: path → the task(s) it shapes → the rule(s) the executor follows there
(mandatory ones always; others only where their scope fits this plan's work). A remediation playbook
with a rule for new work contributes that rule. Skipped playbooks appear only where a reader would
expect them, with one line why. "None apply" is a valid entry.

## 🔒 Authority matrix

| Operation | Allowed now / gated / permission needed / prohibited | Evidence or gate |
|---|---|---|
| Read-only inspection | | source check |
| Modify isolated files / branch | | dirty-work preservation |
| Install project-scoped dependency | | pinned, project environment |
| Commit / publish a feature branch | | tests + staged diff review |
| Merge / tag / release / deploy | | separate authorization |
| Live APIs / downloads / deletion / process control | | safe fixture or explicit approval |
| Paid subagents (Sonnet/Opus…) beside the main driver | only when the USER explicitly asked | `paid-subagents: allowed [model: M] [calls: N] — source-session: <sid> — "<user's verbatim words>"` |

**Paid-subagents row:** include it only when the user asked for paid agents in this planning
session; copy their words verbatim and this session's id. A cap is optional — uncapped is
legitimate; `calls: N` is your ESTIMATED minimum and the arming tool adds headroom (free-agents
`fa_paid_grant.py --plan <this plan>` stores `max(2N, N+4)`, proving the quote in that session).

For every row that needs separate user permission, write the exact question beside it. On reaching
that gate the executor asks ONE question (AskUserQuestion when interactive) with the gate, the
evidence its prerequisites are met and the options — then STOP. Never a recurring check-in that
restates the gate: a human gate that is only reported, never asked, reads as a stall.

## 🤝 Delegated and parallel steps

One row per step another agent does (any shape, parallel allowed — item 11; patterns A–E in
[delegated-execution.md](delegated-execution.md)). "None — the executor does every step" is a valid
entry.

| Step | Who (resolved at run time) | May touch (pattern + worktree / lane globs / read-only) | Rejoins how (integrator, order, gate) | Checked how (rerun + discriminant + DETECT) | Fallback |
|---|---|---|---|---|---|

Shared runtime (ports, servers, caches): owner or per-agent scratch instance, one line each.
Integrator-owned files (changelog, version files, lockfiles, generated artifacts): list them.

## 🛑 Phase 0 — forced preflight

**Objective:** correct source, tools, branch and work-preservation strategy.
**Actions:** three-sentence strategy FIRST; then read-only inventory, local instructions, live status,
baseline test run. Preserve relevant dirty files before isolated edits. Stop on unresolved ambiguity.
**🧪 Receipt 0:** read-only command output, source map, dirty-path reconciliation, baseline counts.

## Per task / phase (append to each task of the base plan)

**Discriminant:** the known-bad input or isolated mutation that must fail; the good case that passes.
**🧪 Receipt:** raw non-secret stdout/stderr, exit status, state assertions; failure → STOP / diagnose
/ fix / rerun.
**🚫 Do-not (here):** every Do-not line whose AT names this task, repeated verbatim, with its DETECT
run as part of the receipt.

## 🧨 Adversarial review

For each material risk: **tempting shortcut → plausible false success → concrete harm → rule →
detecting test/receipt**. Cover source provenance, dirty work, tool selection, tests, side effects,
compatibility, process cleanup and authorization. List the risks that cannot be tested safely.

## 🚫 Do-not list (inversion pass — mandatory)

*Premortem: it is a week after execution and this plan certainly failed. Why?* One line per credible
cause, each copied into the task its AT names:

- **DON'T** <precise action: command, path or step> → **INSTEAD** <the positive action> →
  **DETECT** <receipt, test or guard that fails> → **AT** <task / step it is repeated in>
- **False success (plan-level):** <what would look done while the goal is unmet> → **DETECT** <receipt> →
  **AT** <task / step>

## 🏁 Final review and delivery

What is implemented versus merely planned? Which receipts ran? Which tests did not? Is user work
preserved? Were secrets or global/live systems touched? Do direct and interactive behaviour match the
contract? Did the run stop before its authorization boundary? Did every Do-not line's DETECT run, and
if one fired, was that phase stopped and fixed? Which agent did each delegated step, and how was its work checked? Was the delivered artifact reread?
