"""2.7.0: `lasting-plans probe <plan>` — authoring-time barrier against the two most common
free-model plan defects measured 2026-12-14 (resume-interrupted handover-gap plan v3): a
named command/path that does not exist (`rtc-ship` CLI, `bin/rtc-ship.sh`) and a plan whose
own files are untracked, so a worktree cut from HEAD does not contain them."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
from lasting_plans import probe  # noqa: E402


def _repo(tmp):
    r = Path(tmp) / "repo"
    (r / "hooks").mkdir(parents=True)
    (r / "hooks" / "real.py").write_text("x = 1\n")
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(["git", "-C", str(r), "add", "hooks/real.py"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "init"], check=True)
    return r


def _plan(repo, text, track=True, name="plan.md"):
    p = repo / name
    p.write_text(text)
    if track:
        subprocess.run(["git", "-C", str(repo), "add", name], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "plan"], check=True)
    return p


def _status(res, token):
    return {f["token"]: f["status"] for f in res["findings"]}.get(token)


def test_existing_path_and_command_pass():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Edit `hooks/real.py:12` then run `git status --short`.\n")
        res = probe.probe(str(p))
        assert _status(res, "hooks/real.py:12") == "OK"
        assert _status(res, "git status --short") == "OK"
        assert res["exit"] == 0, res


def test_missing_command_fails():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Ship with `rtc-ship-zzq <worktree> 1.0 title`.\n")
        res = probe.probe(str(p))
        assert _status(res, "rtc-ship-zzq <worktree> 1.0 title") == "MISSING"
        assert res["exit"] == 1


def test_missing_path_fails():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Run `bin/rtc-ship.sh` from the repo.\n")
        res = probe.probe(str(p))
        assert _status(res, "bin/rtc-ship.sh") == "MISSING"
        assert res["exit"] == 1


def test_untracked_plan_fails():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Edit `hooks/real.py`.\n", track=False)
        res = probe.probe(str(p))
        assert any(f["status"] == "UNTRACKED" and f["token"].endswith("plan.md")
                   for f in res["findings"]), res
        assert res["exit"] == 1


def test_untracked_referenced_input_fails():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        (repo / "spec.md").write_text("spec\n")
        p = _plan(repo, "Spec: `spec.md` is in `./spec.md`.\n")
        res = probe.probe(str(p))
        assert _status(res, "./spec.md") == "UNTRACKED"
        assert res["exit"] == 1


def test_negated_line_placeholder_create_and_ignore_are_skipped():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "\n".join([
            "There is no `bin/rtc-ship.sh` in this repo.",
            "Worktree `../.wt/<name>` and `$HOME/x/y`.",
            "- Create: `hooks/new_thing.py`",
            "probe-ignore: interrupted-sub",
            "Run `interrupted-sub --include-picked-up`.",
            "Edit `hooks/real.py`.",
        ]) + "\n")
        res = probe.probe(str(p))
        bad = [f for f in res["findings"] if f["status"] in ("MISSING", "UNTRACKED")]
        assert not bad, bad
        assert res["exit"] == 0


def test_identifiers_and_values_are_not_probed():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, 'Call `_run_auto` with `window: "none"` and `picked_up_by(...) == "x"`; '
                        "edit `hooks/real.py`.\n")
        res = probe.probe(str(p))
        assert [f["token"] for f in res["findings"]] == ["hooks/real.py"], res["findings"]


def test_real_plan_false_positive_shapes_are_skipped():
    # Shapes measured on the real handover-gap v3 plan (2026-12-14).
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "\n".join([
            "A `/offload` dispatch per milestone.",                   # slash command
            "Mirror `fa_lineage.driver/overdue/driver_stalled`.",     # 'or' written as a slash
            "Run `git worktree add ../.wt/new-tree -b topic`.",       # destination, created by the command
            "probe-ignore: inbox/",
            "Reads `inbox/` read-only.",                              # ignored single token
            "Then `git -C . status` and `python3 hooks/real.py`.",
        ]) + "\n")
        res = probe.probe(str(p))
        bad = [f for f in res["findings"] if f["status"] != "OK"]
        assert not bad, bad
        assert res["exit"] == 0


def test_command_file_argument_is_checked():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Gate: `python3 tests/test_gone.py && python3 hooks/real.py`.\n")
        res = probe.probe(str(p))
        assert [f["status"] for f in res["findings"]] == ["MISSING", "OK"], res["findings"]


def test_zero_probes_is_a_failure():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Nothing checkable here, just `_identifiers`.\n")
        res = probe.probe(str(p))
        assert res["exit"] == 1 and res["empty"] is True


def test_cli_json_and_exit_code():
    with tempfile.TemporaryDirectory() as t:
        repo = _repo(t)
        p = _plan(repo, "Run `bin/rtc-ship.sh`.\n")
        r = subprocess.run([sys.executable, str(ROOT / "bin" / "lasting-plans.py"), "probe",
                            str(p), "--json"], capture_output=True, text=True,
                           env=dict(os.environ, HOME=t))
        assert r.returncode == 1, r.stderr
        data = json.loads(r.stdout)
        assert data["findings"][0]["status"] == "MISSING"
