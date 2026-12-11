# 📜 Lasting Plans

**Claude Code deletes your plans.** At session start it removes top-level files in its
plans folder (`~/.claude/plans`) that are older than `cleanupPeriodDays`, which defaults to
**30 days**. That is the setting's documented retention behaviour, not a bug. A Git repo
*inside* that folder does not help: the old blobs stay in history, but the working
documents vanish and nothing tells you. Lasting Plans keeps a permanent, visible copy of
every plan somewhere the sweep never looks:

- `~/Claude-plans`: **one archive** whose paths mirror your plans folder exactly
  (`~/.claude/plans/_PLAYBOOKS/x.md` is archived at `~/Claude-plans/_PLAYBOOKS/x.md`).
  Playbooks, handbooks, workflows and manuals are a *label* on the sidecar, not a
  separate folder of their own.

The archive is its own **local Git repo**, so every revision is kept. Nothing is ever
deleted when the source copy disappears. It needs no account and no network. Local Git
history is *not* an off-machine backup; for that, add an optional **private** remote
([Remote backup](#remote-backup-optional)).

**Upgrading from 1.x?** The two archives (`~/Claude-plans` + `~/Claude-playbooks`) are
merged automatically into the one mirrored archive on the first watcher/hook pass
(`lasting-plans repair` does it now): full history of both is kept, every document moves
to its source path, and `~/Claude-playbooks` becomes a symlink to
`~/Claude-plans/_PLAYBOOKS` (the old folder is moved — never deleted — under the state
dir's `retired-archives/`). The GitHub repos are left untouched.

## Requirements and floor

Base floor = an untouched Mac: `/bin/sh`, `/bin/bash` 3.2, **no** Command Line Tools
(`/usr/bin/python3` is then only Apple's installer shim, which is never executed), no Homebrew.
Every entry point is a *door* routed through `bin/lp-door` (vendored `lib/door/`, drift-gated
by `door-kit check`):

| door | base-floor verdict | root-free route |
|---|---|---|
| `lasting-plans` CLI (`bin/lasting-plans` sh wrapper → `lp-door` → `bin/lasting-plans.py`) | REASON | CLT (`xcode-select --install`), or on a TTY one confirmed private uv-fetched Python (~20 MB) |
| SessionStart hook (`hooks/session-start.py` via `lp-door --hook`) | WORKS (one reason on stdout, exit 0) | same |

Full compatibility at the floor: **partial** — every door works or prints one reason naming the
root-free route; a non-interactive door (a hook) never downloads anything.
`tests/test_doors.sh` asserts WORKS/REASON for every door at the base floor
(`floor-sandbox.sh macos --probe`). Floors declared in `rtc-ship.json`: `python_floor` 3.9,
`shell_floor` 3.2 (door tests as the floor test command).

## Install

```
/plugin marketplace add haiggoh/get-haiggoh
/plugin install lasting-plans@haiggoh
```

The first Claude Code session after install sets everything up:

1. It creates the archive repo, refusing to touch a non-empty folder that isn't
   already a Git repo, or one nested inside another repo.
2. It imports every plan in your plans folder, subfolders included.
3. On macOS, it installs the watcher LaunchAgent, `com.haiggoh.lasting-plans`.

A one-line notice tells you it happened. To opt out of the watcher:

```
lasting-plans scheduler uninstall                     # removes only its own job
lasting-plans settings set scheduler_enabled false    # and keep it off on later sessions
```

## How it stays current

The watcher is a **watch folder**, not a timer. It holds kqueue watches on every
directory in the source tree and the archive, so it wakes the moment a file
*enters, leaves, or moves between subdirectories*. A catch-up scan every
`interval_seconds` (default 900 = 15 min) picks up in-place edits, which don't change a
directory, and anything missed while the Mac slept. It runs without Claude Code open.

The LaunchAgent runs a stable copy of the code in `~/.local/share/lasting-plans/`, never
the versioned plugin cache, so a plugin update can't leave it pointing at a deleted path.
The session hook re-stages that copy when the plugin version changes.

## Background repair (no tasks on your plate)

After every watcher/hook scan, Lasting Plans runs a **safe, idempotent repair pass in the
background** (`lasting-plans repair` runs it now; `--dry-run` previews it): it migrates a
v1 two-archive layout, commits pending copies, restores vanished archive documents
(unless you put them in the Trash), re-applies lost dates/tags, sorts completed plans into
`_ARCHIVED/` and playbooks into `_PLAYBOOKS/`, moves at-risk top-level plans into
`_SAVED-FROM-CLEANUP/` *before* Claude Code's 30-day cleanup deletes them, and puts back
any it already took. Every fix is logged (`repairs.jsonl`) and shown in `lasting-plans doctor`.

The session banner speaks **only when auto-repair could not fix something** (after
`alert_min_attempts` attempts and `alert_after_hours` hours) or for a true emergency —
never for routine pending work. Opt out any time in the menu (`lasting-plans` on a TTY →
`behaviour`) or with `settings set auto_repair off`; then the banner lists pending items
again, as before 2.0.

## What it guarantees

- **No deletion propagation.** When the source copy disappears (swept or deleted), the
  archive copy stays, and nothing is untracked or committed as a deletion.
- **No silent overwrite.** If you edited the archive copy and the source changed too, the
  source version is saved alongside as `… (source edit <stamp>).md`. A file with the same
  name that is a different document gets `… (2).md`. Prose is never auto-merged.
- **Moves are followed.** Moving a plan between subfolders moves its archive copy and
  keeps its identity and history.
- **Only its own paths are staged.** Unrelated files in an archive stay untracked.
- **Symlinks, hidden files and anything outside the source root are ignored.**
- **Half-written files wait.** A file must be unchanged for 2 s and read identically
  before it is imported.
- **Case-only renames are one rename.** Renaming `_playbooks` to `_PLAYBOOKS` in the
  source moves the archive entries in a single `R` commit — never a `… (2).md` copy.

## Metadata Git can't store

Git records neither creation (birth) time nor Finder colour tags. Each document therefore
has a sidecar, `.lasting-plans/docs/<id>.json`, holding:

- its stable id and source path history
- content hashes
- creation and modification times, **each with its provenance** (`filesystem birthtime`,
  `user`, `recovered: …`, `unknown`). The 1984-01-24 date macOS shows for a file with no
  creation date is recorded as `unknown`, not as a date.
- Finder tags

The archive file itself also gets the dates and tags applied. Tags are **additive**: tags
you put on an archive copy are never removed. After a fresh clone, `lasting-plans meta
<ref> --apply` puts the recorded metadata back on the file. If you know a better date
than the filesystem does (from an old backup, say), record it:
`lasting-plans meta <ref> --created 2026-07-01 --modified 2026-08-03T10:15`.

### Recovering dates after a documented loss

If a backup or migration reset many documents' dates to the moment they were copied,
`recover-dates` repairs them. It never runs on its own: you name the window in which the
wrong dates landed.

```
lasting-plans recover-dates --since 2026-09-24T00:00Z --until 2026-09-25T00:00Z \
    [--mtimes recovery.tsv]                       # dry run: shows every proposed change
lasting-plans recover-dates … --apply --reason "restored from claude-migration backup"
```

For each document whose recorded creation date falls in that window (or is unknown), it
uses the strongest evidence available: a backup-verified modification time from
`--mtimes` (rows with verdict `exact` only), a labelled date near the top of the text
(`**Date:** 2026-08-19`, `Created: …`, `Written: …`), a date in the H1, a date in the file
name, or, failing all of those, the recovered last edit as an **upper bound**. It only ever
moves a date *earlier*, never later than the last edit or today. The evidence is written
into `created_source`, the old value and your `--reason` are kept in `date_recovery`, and
later scans never overwrite a recovered date.

### Folder tags

Finder tags on folders in the plans folder are mirrored onto the same folders in the
archive (only folders that hold archived documents exist there), recorded in
`.lasting-plans/folders.json`, and put back by `remote clone`. Like file tags they are
additive: a tag is never removed from an archive folder.

## Remote backup (optional)

Each archive can have its own **private** Git remote. Nothing is pushed until you set one.

```
lasting-plans remote create-github you/Claude-plans            # creates it PRIVATE (needs gh)
lasting-plans remote set git@host:you/plans.git [--confirm-private]
lasting-plans remote status [--verify]     # --verify reads the remote's tip now
lasting-plans remote push
lasting-plans remote off                   # keeps the local archive; deletes nothing remotely
lasting-plans remote clone URL             # new machine: clone + re-apply dates and tags
```
(The legacy `plan`/`playbook` kind argument is still accepted and ignored — there is one archive now.)

- **Private only.** A GitHub URL is checked with `gh`; a public repo is refused. A URL whose
  privacy can't be checked needs `--confirm-private`.
- **Pushed means read back.** After a push the remote's tip is read back and compared with
  the local commit. Only a match counts as `in sync`. A rejected, failed or offline push is
  `pending remote`, and `status` exits 5 until it clears.
- **Never forced.** If the remote moved on (someone else pushed), the push fails and stays
  pending; resolve it yourself.
- **Auto push** (`remote_push: auto`, the default once a remote is set): the watcher and
  `sync` push after each scan that committed something. Nothing is contacted when HEAD
  already matches the last verified push. `settings set remote_push manual` switches to
  `remote push` only.
- It never prompts for credentials (a background job can't answer); use a credential helper
  or SSH key. The remote is registered as `lasting-plans`, so remotes you added are left alone.

## CLI

`get-haiggoh apply` (0.8.0 or later) also puts `lasting-plans` on your own shell `PATH`, through the
`shortcuts` file at this plugin's root.

`lasting-plans` on a terminal shows a dashboard and a numbered menu. Each choice echoes
the equivalent command and runs the same code. Piped or with a subcommand, it never
prompts.

```
lasting-plans status                  # what's protected, what isn't, watcher state
lasting-plans sync [-v]               # scan once now
lasting-plans list [--type plan|playbook] [--limit N --offset M]
lasting-plans search "words" [--regex]   # FULL text, not previews
lasting-plans show <ref> [--full]
lasting-plans history <ref>           # content vs metadata-only commits
lasting-plans diff <ref> [REV_A [REV_B]]
lasting-plans meta <ref> --created D --modified D --tag T | --apply
lasting-plans reclassify [<ref> plan|playbook]   # no ref: list what the classifier would move
lasting-plans recover-dates --since D [--until D] [--mtimes TSV] [--apply --reason R]
lasting-plans remote status|set|create-github|push|off|clone …
lasting-plans label [<ref> --add X --remove Y]  # no ref: every label with its count
lasting-plans doctor
lasting-plans settings show|set KEY VALUE|reset KEY
lasting-plans scheduler install|uninstall|status
lasting-plans watch [--once]          # what launchd runs
lasting-plans setup [--no-scheduler]  # what the first session runs
```

### Finding things in the library

```
lasting-plans list --group-by month|year|day   # by CREATION date; `unknown` always last
lasting-plans list --label infra --label cost  # documents with all of these labels
lasting-plans search "words" --history         # every committed revision, deleted text too
lasting-plans show <ref> --rev 1               # the first imported text
lasting-plans diff <ref> 1 latest              # any two revisions
```

A revision is `N` (1 = the first imported text), `-N` (N back from the latest), `first`,
`latest`, `@YYYY-MM-DD` (the text as it was that day), or a commit sha. Only commits that
changed the **text** are revisions. Moves, tag and label changes, and scans that found
nothing aren't, so `show` reports an honest update count and rate per 30 days.

`show` keeps three dates apart: **created** (with where that date came from, possibly
`unknown`), **first seen** (when Lasting Plans first imported it) and **last content edit**.
A Git commit date is when the archive recorded a change, so it is never passed off as a
creation date, and a document with no known creation date goes in the `unknown` group.

**Labels** are your own topic words, stored in the sidecar, so they travel with a clone and
work on every OS. They're separate from Finder tags and never change whether a document is
a plan or a playbook.

`--json` on every command. `<ref>` is an id, an id prefix, or a unique path fragment.
Exit codes: 0 ok, 1 error, 2 usage, 3 not found, 4 ambiguous, 5 pending/unhealthy.

Settings live in `~/.config/lasting-plans/config.json`, outside the plugin cache. You can
change the source (`source_dir`; by default it is discovered from `CLAUDE_CONFIG_DIR` /
`plansDirectory`), both archive roots, the interval, and per-file classification
overrides. Unknown keys are preserved.

## Classification

Only the **folder names, filename and first Markdown H1** are read, never the body. A
document is a playbook when:

- it sits in a folder named `playbooks`, `handbooks` or `workflows` (a leading `_` is fine,
  so `_PLAYBOOKS/` counts), or
- its filename or H1 *starts or ends* with *playbook* or *handbook*
  (`Playbook_ …`, `… — Playbook`, `Release Playbook (v2)`), or
- it uses *manual* or *workflow* as a noun (`Manual: …`, `Workflow — …`, `User Manual`,
  `Plugin Release Workflow`, `…-manual.md`).

A mention mid-sentence doesn't count: "…plan and playbook preservation…" is a plan, and so
are `manual-installation-plan.md` and `workflow-fix-plan.md`. Override per file with
`settings set classify_overrides '{"path.md": "playbook"}'`.

A rule change never moves documents on its own. `lasting-plans doctor` lists documents the
current rule would file differently, and `lasting-plans reclassify <ref> plan|playbook`
moves one: it adds it to the other archive and removes it from the first, one commit in
each, with the same id and a `type_history` entry. A reclassified document stays put.

## Platform support

| | Import, CLI, Git | Watcher | Birth time / Finder tags |
|---|---|---|---|
| macOS | ✅ tested | ✅ launchd + kqueue, tested | ✅ tested (birth time via `SetFile`, Xcode CLT) |
| Linux | preview (untested) | manual: run `lasting-plans watch` | recorded as `unknown` / not applied |
| Windows | not supported | none | none |

System tools (`SetFile`, `launchctl`) are always run by absolute path, and extended
attributes are read through libc rather than any `xattr` program, so a same-named tool on
your `PATH` (pipx's `xattr`, for one) can't change what Lasting Plans does. `doctor` tells
you when your PATH has such a shadow.

## Not yet

Waypoints link badges, reverse import back into Claude's plans folder, and restore-by-id.

## License

MIT
