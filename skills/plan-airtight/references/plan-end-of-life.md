# Plan end-of-life (moved verbatim from SKILL.md, lasting-plans 2.3.0)

**End-of-life — never leave a pushed-unmerged docs branch** (waypoint plan-airtight-must-specify,
incident 2026-11-15): when the plan is done,
- plan lives in `~/.claude/plans` → the closing `lasting-plans complete "<plan>"` sets
  `**Status:** completed` and moves the plan to `_ARCHIVED/` in one committed rename (the
  archive backup follows; `auto_sort` does the same automatically after `complete_quiet_days`
  for finished-looking plans). Done — nothing else to reap.
- plan lives in a repo (`docs/superpowers/plans/`) → flip `**Status:**` to `completed` on a
  short-lived `docs/plan-<x>-complete` branch and push it. That docs-only commit must be
  fast-forward merged to the default branch by the user (executors must not merge), or the
  plan moved to `_ARCHIVED/` instead — either way the worktree is removed and the remote
  branch deleted afterwards. Then bump the plugin version and ship through the normal
  release path (`rtc-ship` / `claude plugin update`).
