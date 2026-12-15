"""2.7.0 QC M1 (2026-12-14): mutation-proofs for the probe barrier, plus the blockers and
false-positive shapes the M1 review found. Each test names the mutation or finding it pins, so
breaking the tool's core purpose turns at least one test here red."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_probe import _plan, _repo, _status  # noqa: E402

from lasting_plans import probe  # noqa: E402


def test_r1_missing_command_without_placeholder_fails():
    # Mutation (probe.py:120): `elif CLI_WORD_RE.match(first)` -> `and "<" in tok` would
    # skip every command without a placeholder. A token without `<>` must still be checked.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Ship with `fake-cli-zzq --flag`.\n")
        res = probe.probe(str(p))
        assert _status(res, "fake-cli-zzq --flag") == "MISSING"
        assert res["exit"] == 1


def test_r2_missing_path_outside_bin_and_tests_fails():
    # Mutation (probe.py:93): `if not os.path.exists(p)` -> `and ("bin" in p or "tests" in p)`
    # would stop checking paths anywhere else in the repo.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Read `docs/absent-zz.md`.\n")
        res = probe.probe(str(p))
        assert _status(res, "docs/absent-zz.md") == "MISSING"
        assert res["exit"] == 1


def test_r3_untracked_plan_with_custom_name_fails():
    # Mutation (probe.py:133): `if st == "UNTRACKED"` -> `and "plan.md" in plan` would stop
    # flagging any plan not named plan.md.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Edit `hooks/real.py`.\n", track=False, name="handoff.md")
        res = probe.probe(str(p))
        assert any(f["status"] == "UNTRACKED" and f["token"].endswith("handoff.md")
                   for f in res["findings"]), res
        assert res["exit"] == 1


def test_r4_prose_create_word_does_not_skip_the_line():
    # Mutation (probe.py:19 + the match call at 104): the pattern-only form is a NO-OP while
    # CREATE_RE is used as .match(ln): the "^<optional bullet>Create:" anchor and .match both
    # pin to line start. The effective mutation is .match -> .search AND dropping the anchor,
    # drilled 2026-12-14 (pattern-only form stayed green; both changes together go red).
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Run `absent-tool-zzq --build` to create the artifacts.\n")
        res = probe.probe(str(p))
        assert _status(res, "absent-tool-zzq --build") == "MISSING"
        assert res["exit"] == 1


def test_r5_zero_probes_without_backticks_is_a_failure():
    # Mutation (probe.py:136): `empty = not findings` -> `and any("`" in l ...)` would let a
    # plan with no backticks at all exit 0.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Just prose, nothing to probe here.\n")
        res = probe.probe(str(p))
        assert res["empty"] is True and res["exit"] == 1


def test_negation_binds_to_the_token_it_precedes():
    # Blocker 1/2: a negation word anywhere on the line must not blind every token; a stated
    # absence ("There is no `x`") is skipped, but a replacement claim after it is probed.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "\n".join([
            "Run `foo-cli-zzq --bar` and do not skip it.",
            "There is no `bin/legacy-zz.sh`, use `bin/replacement-zz.sh` instead.",
            "Edit `hooks/real.py`.",
        ]) + "\n")
        res = probe.probe(str(p))
        assert _status(res, "foo-cli-zzq --bar") == "MISSING"
        assert _status(res, "bin/replacement-zz.sh") == "MISSING"
        assert _status(res, "bin/legacy-zz.sh") is None, res["findings"]
        assert res["exit"] == 1


def test_root_level_file_word_is_checked():
    # Blocker 4: `spec.md` with no slash is a path claim, not an identifier.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "root-ok.py").write_text("x = 2\n")
        subprocess.run(["git", "-C", str(repo), "add", "root-ok.py"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "root"], check=True)
        p = _plan(repo, "Edit `root-ok.py` and inspect `absent-script-zz.py`.\n")
        res = probe.probe(str(p))
        assert _status(res, "root-ok.py") == "OK"
        assert _status(res, "absent-script-zz.py") == "MISSING"
        assert res["exit"] == 1


def test_version_and_branch_ref_tokens_are_not_paths():
    # FP 13: `release/v2.0` and `1.0` are versions/refs, not missing files.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Merge branch `release/v2.0` into main and ship `1.0`.\n")
        res = probe.probe(str(p))
        assert [f["token"] for f in res["findings"]] == [], res["findings"]


def test_dirty_plan_fails():
    # Blocker 14: dirty is as fatal to a worktree cut from HEAD as untracked.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Edit `hooks/real.py`.\n")
        p.write_text("Edit `hooks/real.py`.\n- dirty line\n")
        res = probe.probe(str(p))
        assert any(f["status"] == "DIRTY" and f["token"].endswith("plan.md")
                   for f in res["findings"]), res
        assert res["exit"] == 1


def test_shell_builtin_passes_and_its_file_argument_is_checked():
    # FP 10: `source` has no PATH entry; its file argument is still probed.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / ".envrc").write_text("export X=1\n")
        subprocess.run(["git", "-C", str(repo), "add", ".envrc"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "envrc"], check=True)
        p = _plan(repo, "Run `source .envrc` then `source .profile`.\n")
        res = probe.probe(str(p))
        assert _status(res, "source .envrc") == "OK"
        assert _status(res, ".profile") == "MISSING"
        assert res["exit"] == 1


def test_assignment_token_is_skipped():
    # FP 9: `user.name = "Alice"` is a config expression, not a command.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, 'Set `user.name = "Alice"` in the config; edit `hooks/real.py`.\n')
        res = probe.probe(str(p))
        assert [f["token"] for f in res["findings"]] == ["hooks/real.py"], res["findings"]


def test_chained_commands_are_each_checked():
    # Finding 7: commands chained after && / ; / || are probed too.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Gate: `git status && absent-tool-zzq --check`.\n")
        res = probe.probe(str(p))
        assert _status(res, "git status") == "OK"
        assert _status(res, "absent-tool-zzq --check") == "MISSING"
        assert res["exit"] == 1


def test_path_command_checks_its_file_arguments():
    # Finding 6: `./scripts/run.sh configs/missing.json` — a path-first command checks args.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "scripts").mkdir()
        (repo / "scripts" / "run-ok.sh").write_text("#!/bin/sh\n")
        subprocess.run(["git", "-C", str(repo), "add", "scripts/run-ok.sh"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "script"], check=True)
        p = _plan(repo, "Run `./scripts/run-ok.sh configs/absent-zz.json`.\n")
        res = probe.probe(str(p))
        assert _status(res, "./scripts/run-ok.sh") == "OK"
        assert _status(res, "configs/absent-zz.json") == "MISSING"
        assert res["exit"] == 1


def test_gitignored_input_is_flagged():
    # Finding 16: ignored files are absent from a worktree cut from HEAD too.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / ".gitignore").write_text("secret-zz.txt\n")
        (repo / "secret-zz.txt").write_text("s\n")
        subprocess.run(["git", "-C", str(repo), "add", ".gitignore"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "ignore"], check=True)
        p = _plan(repo, "Read `secret-zz.txt` before running.\n")
        res = probe.probe(str(p))
        # Re-QC item 29: "!!" gets its own status - an ignored file is not "untracked".
        assert _status(res, "secret-zz.txt") == "IGNORED"
        assert res["exit"] == 1


def test_plan_outside_any_git_repo_fails():
    # Finding 17: unverifiable git state is a failure, not a silent pass.
    with tempfile.TemporaryDirectory() as t:
        plan = Path(t) / "loose.md"
        plan.write_text("Edit `hooks/real.py`.\n")
        res = probe.probe(str(plan))
        assert any(f["status"] == "NOGIT" for f in res["findings"]), res
        assert res["exit"] == 1


def test_render_is_ascii_safe():
    # NIT 19: output must print under an ASCII/LC_ALL=C terminal.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Run `bin/rtc-ship.sh`.\n")
        res = probe.probe(str(p))
        res["findings"].append({"token": "x", "line": 1, "status": "NOGIT",
                                "detail": "outside any git repository"})
        probe.render(res).encode("ascii")


def test_negation_with_intervening_prose_still_probes():
    # Re-QC item 23: a negation word anywhere in the prefix is too wide - a token after
    # intervening prose ("There is no simpler way: run `x`") is not a stated absence.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "\n".join([
            "There is no simpler way: run `absent-cli-zzq --dry-run`.",
            "There is no `bin/legacy-zz.sh`, use `bin/replacement-zz.sh` instead.",
            "Edit `hooks/real.py`.",
        ]) + "\n")
        res = probe.probe(str(p))
        assert _status(res, "absent-cli-zzq --dry-run") == "MISSING"
        assert _status(res, "bin/replacement-zz.sh") == "MISSING"
        assert _status(res, "bin/legacy-zz.sh") is None, res["findings"]
        assert res["exit"] == 1


def test_redirection_target_is_not_an_argument():
    # Re-QC item 24: `cat in.txt > out.txt` - out.txt is created by the command.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Save with `cat hooks/real.py > absent-out.txt`.\n")
        res = probe.probe(str(p))
        assert [f["token"] for f in res["findings"]] == ["hooks/real.py"], res["findings"]
        assert res["exit"] == 0, res


def test_untracked_directory_is_flagged():
    # Re-QC item 27: a handed-over directory is as absent from a HEAD worktree as a file.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "stray-dir").mkdir()
        (repo / "stray-dir" / "x.txt").write_text("x\n")
        p = _plan(repo, "Inspect `stray-dir/` for outputs.\n")
        res = probe.probe(str(p))
        assert _status(res, "stray-dir/") == "UNTRACKED"
        assert res["exit"] == 1


def test_ignore_entry_silences_a_file_argument():
    # Re-QC item 37: probe-ignore matched only the first word, not file-shaped arguments.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "scripts").mkdir()
        (repo / "scripts" / "run-ok.sh").write_text("#!/bin/sh\n")
        subprocess.run(["git", "-C", str(repo), "add", "scripts/run-ok.sh"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "script"], check=True)
        p = _plan(repo, "probe-ignore: run-ok.sh\nRun `./scripts/run-ok.sh run-ok.sh`.\n")
        res = probe.probe(str(p))
        assert [f["token"] for f in res["findings"]] == ["./scripts/run-ok.sh"], res["findings"]
        assert res["exit"] == 0, res


def test_plan_in_subdirectory_resolves_against_its_own_dir():
    # Re-QC item 1: repo == plan_dir in every other test, so _resolve's plan_dir fallback is
    # unproven (mutation `for base in (repo,):` stayed green suite-wide).
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "docs").mkdir()
        (repo / "docs" / "sibling.md").write_text("x\n")
        subprocess.run(["git", "-C", str(repo), "add", "docs/sibling.md"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "docs"], check=True)
        p = _plan(repo, "Read `sibling.md` next to this plan.\n", name="docs/plan.md")
        res = probe.probe(str(p))
        assert _status(res, "sibling.md") == "OK", res["findings"]
        assert res["exit"] == 0, res


def test_assignment_value_path_is_probed():
    # Re-QC item 18: a `--key=value` token carries a real path; only quoted expressions skip.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Configure `git --git-dir=absent-dir-zz/.git status`.\n")
        res = probe.probe(str(p))
        assert _status(res, "absent-dir-zz/.git") == "MISSING"
        assert res["exit"] == 1


def test_command_v_checks_the_named_command():
    # Re-QC item 19: `command -v <name>` reported OK without ever checking <name>.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Check `command -v rtc-ship-absent` before shipping.\n")
        res = probe.probe(str(p))
        assert any(f["status"] == "MISSING" for f in res["findings"]), res["findings"]
        assert res["exit"] == 1


def test_builtin_directory_target_is_probed():
    # Re-QC item 20: `cd <dir>` targets must exist; the file-shape filter silently skipped them.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Then `cd docs/absent-zz` and continue.\n")
        res = probe.probe(str(p))
        assert _status(res, "docs/absent-zz") == "MISSING"
        assert res["exit"] == 1


def test_long_dotfile_extensions_are_probed():
    # Re-QC item 22: the 7-char extension cap silently skipped .gitignore/.editorconfig.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Read `.gitignore` and `.editorconfig`.\n")
        res = probe.probe(str(p))
        assert _status(res, ".gitignore") == "MISSING"
        assert _status(res, ".editorconfig") == "MISSING"
        assert res["exit"] == 1

def test_command_with_quoted_placeholder_arg_is_probed():
    # 2.7.1 regression: 2.7.0 skipped EVERY token containing a quote, so the two headline
    # lines of the real handover-gap v3 plan (`rtc-ship <worktree> ... "<title>"` and
    # `bin/rtc-ship.sh ... "<title>"`) went unflagged. Quoted values are blanked, not skipped.
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "\n".join([
            'Ship with `rtc-ship-zzq <worktree> <version> "<title>"`.',
            'Run `bin/rtc-ship-zzq.sh <worktree> 0.10.4 "<title>"`.',
            'Set `FOO="bar baz"` and call `x(...) == "y"`; edit `hooks/real.py`.',
        ]) + "\n")
        res = probe.probe(str(p))
        got = {(f["line"], f["status"]) for f in res["findings"]}
        assert (1, "MISSING") in got and (2, "MISSING") in got, res["findings"]
        assert [f["status"] for f in res["findings"] if f["line"] == 3] == ["OK"], res["findings"]
        assert res["exit"] == 1
