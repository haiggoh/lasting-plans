# Dependency floor — what a tool may assume, and what it does when something is missing

Policy for every language and tool a plan ships. Enforced for **Python** and **bash** by
run-to-completion ≥ 1.12.0 (the `python_floor` / `shell_floor` release gates) and check-code ≥ 0.7.0
(edit-time lint); other languages are policy-only until their own enforcement lands.
Every "no admin" claim below rests on a lab run (floor lab, 2026-12-08: a macOS sandbox — a
non-admin account with a curated PATH and `DEVELOPER_DIR=/nonexistent` on a Mac that has Xcode, so
not a clean machine — and a clean Debian 12 VM with no sudo; no password prompt in either); a claim
without a run is labelled.

## Floors

Two floors, and a tool names which one it starts from.

- **Base floor — macOS alone.** Only what ships with the OS: `/bin/bash` **3.2**, `zsh`, `sh`,
  `perl` (5.34), `jq` (1.7.1, Apple build), `curl`, `tar` (BSD, unpacks `.tar.gz`/`.tar.bz2`
  itself), `shasum`, and the system tools (`ps`, `pgrep`, `sysctl`, `sw_vers`, `launchctl`,
  `osascript`, `lsof`, `vm_stat`, …). **No python3, no git**: on an untouched Mac `/usr/bin/python3`
  and `/usr/bin/git` are Command Line Tools (CLT) *shims* that only offer the CLT install (the lab
  simulated "no CLT" with `DEVELOPER_DIR=/nonexistent`, which makes a shim print `xcrun: error:
  missing DEVELOPER_DIR path`; *assumed:* on a real untouched Mac the shim opens an install dialog).
  **Detect before calling:** `xcode-select -p >/dev/null 2>&1` fails when no developer dir is
  installed — then never run `/usr/bin/python3` or `/usr/bin/git`. Any tool must START here: it
  either works, or shows ONE visible reason naming the no-admin route. For a Python tool that route
  is curl → uv → Python.
- **CLT floor — the Command Line Tools present.** Adds Python **3.9** (`/usr/bin/python3`) and git
  (measured on one Mac with Xcode installed: 3.9.6; the lab ran the base floor only).
  Release gates test at this floor: `python_floor` `3.9`, `shell_floor` `3.2`.
- **macOS versions:** the current release and the two before it (macOS 27, 26 Tahoe, 15 Sequoia;
  there is no macOS 25 — numbering jumped from 15 to 26). *Assumed:* `jq` ships on all three
  (measured on 27 only).
- **Linux:** the same journey passes on a Debian 12 floor (bash 3.2, no sudo) once the floor's tool
  list carries `gzip`, `gunzip`, `sha256sum` and `ldd` (all in the Debian base image) — GNU `tar`
  execs `gzip` (BSD tar does not), the installers verify with `sha256sum` (macOS: `shasum`), and uv
  probes `ldd`. That all four are needed is inferred; the passing run had all four. `bzip2` and
  `unzip` are NOT assumed.
- *Not tested:* whether installing the CLT itself needs admin. Secondary source only; never claim it.

## Inventory

What our plugins call, grouped by floor label (extracted from every script, hook and `bin/` file;
each row checked with `grep -n` against the source).

| Dependency | Floor label | Core for | Optional / dev only |
|---|---|---|---|
| python3 | CLT shim | 14 plugins (most hooks and CLIs) | 3 more (dev/optional) |
| bash | base (3.2) | 7 plugins | 3 more |
| git | CLT shim | 3 plugins (resume-interrupted, run-to-completion, watch-your-step) | 13 more |
| curl, sh, ps, pgrep, sleep, osascript, perl, jq, zsh, sysctl, … | base | — | optional features only |
| pytest, gh, GNU parallel | absent | — | dev only (test suites, release tooling) |
| node, npm | absent | — | dev only (one plugin's use unclassified) |
| uv, pipx, brew, tmux, GPU tools (nvidia-smi, …) | absent | — | optional features only |
| claude | absent | — | optional features; dev (plugin test/validate) |

Reading: **python3 and git are the real gaps** — core almost everywhere, and absent on the base
floor. Everything else core is base. Nothing absent is core.

## Install chain

Edges are "B installs with no admin once A exists", each from a lab step that exited 0 on BOTH
floors as a non-admin / no-sudo user with no password prompt, every installed file under `$HOME`
(writes outside `$HOME`, e.g. to `/tmp`, were not scanned):

```
base (curl, tar, bash, shasum | Linux: gzip, sha256sum)
 ├─ uv   (curl -fsSL https://astral.sh/uv/install.sh | sh)  → ~/.local/bin/uv
 │   ├─ uv python install 3.12      → a managed CPython under ~/.local/share/uv
 │   └─ uv tool install <cli>       → ~/.local/bin/<cli>      (ruff tested)
 ├─ pixi (curl -fsSL https://pixi.sh/install.sh | bash)    → ~/.pixi/bin/pixi
 │   └─ pixi global install git     → ~/.pixi/bin/git         (conda-forge)
 ├─ mise (curl https://mise.run | sh)                       → ~/.local/bin/mise
 │   └─ mise use -g node@lts → npm config set prefix ~/.local → npm i -g <cli>
 └─ Claude Code native installer (curl -fsSL https://claude.ai/install.sh | bash)
brew — a node ONLY when already present (its standard install needs root: documented, not run)
```

Traps: the lab set `npm config set prefix ~/.local` BEFORE `npm i -g` and that worked; a global
install into a root-owned prefix (a system node) needs root — assumed, not run. The
installers edit shell rc files inside `$HOME`, so the new bin dir is on PATH only in a NEW shell —
a tool that installs a dependency must call it by its absolute path in the same run.

## Route per dependency

| Need | First route | Documented alternative | No-admin path? |
|---|---|---|---|
| Python ≥ floor | uv → `uv python install` | the CLT's 3.9 when present (not a lab run) | yes |
| A Python CLI | `uv tool install` | pipx (needs a Python first; untested) | yes (uv route) |
| git, other binaries | pixi `global install` | micromamba (lab) — passes on macOS; on Linux its `.tar.bz2` needs `bzip2` | yes |
| node / npm | mise | fnm (lab) — on macOS only with `--force-no-brew` (the default installer requires Homebrew); on Linux needs `unzip` | yes |
| gh, GNU parallel, tmux | pixi (conda-forge) | brew if present | *assumed* — not run in the lab |
| GPU / vendor tools | none | vendor installer | no — feature stays off |

## When a dependency is missing

- **Only that feature is off.** The rest of the tool keeps working; never a hard failure for an
  optional dependency, never a silent degrade.
- **One visible reason, shown once** — once per session for a hook, once per run for a CLI —
  naming the dependency and the no-admin route as a command the user can paste.
- **Offer to install** when a no-admin route exists AND stdin is a TTY: ask once, remember the
  answer, and print alongside the prompt the reset: a named command, flag or env var that clears
  the stored answer. Non-interactive (hooks, CI, a headless
  run): never prompt — print the reason plus the command and continue.
- A dependency with no no-admin path says so; it never suggests `sudo` as the fix.

## What a repo declares

- **Python packages:** `requires-python = ">=3.9"` (or higher, if the code needs it — then the
  base-floor route installs that version via uv, and the reason says so).
- **`rtc-ship.json`:** `"python_floor": "3.9"` and/or `"shell_floor": "3.2"`, each with an optional
  `<kind>_floor_test_cmd` (defaults to `test_cmd`; a pytest repo must declare one). The release
  gate then runs the suite UNDER that interpreter and fails when it is absent.
- **Never declare a floor that was not run.** A floor is a claim; its receipt is a green gate run at
  that floor, not a reading of the code.
- Lint backs the declaration (check-code ≥ 0.7.0, at edit time): module-top imports newer than the
  Python floor (GATED-IMPORT), bash-4-only syntax in shipped shell (BASH4-ONLY), and the silent
  shape `NAME=$(… 2>/dev/null …) || NAME=` that turns a failure into an empty value (SILENT-STDERR,
  advisory).
