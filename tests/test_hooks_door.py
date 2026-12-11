"""Door routing for hooks.json plus the spawn seam (floor rollout Task 7, lasting-plans)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _hooks():
    return json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))


def test_session_start_routes_through_the_door_wrapper():
    cmds = [h.get("command") for e in _hooks()["hooks"].values()
            for hh in e for h in hh.get("hooks", [])]
    assert cmds, "no hooks registered"
    for c in cmds:
        assert c.startswith('sh "${CLAUDE_PLUGIN_ROOT}/bin/lp-door" --hook '), c
    assert any("hooks/session-start.py" in c for c in cmds)


@pytest.mark.skipif(sys.platform != "darwin",
                    reason="the CLT-shim simulation (DEVELOPER_DIR=/nonexistent) is macOS-only")
def test_hook_command_survives_a_no_clt_spawner_path(tmp_path):
    # spawn seam: run the exact SessionStart command under the worst spawner PATH —
    # /usr/bin:/bin with DEVELOPER_DIR=/nonexistent makes /usr/bin/python3 Apple's
    # installer shim, which the door must not execute. Hook mode prints ONE reason on
    # stdout and exits 0, so the session never breaks.
    cmd = next(h["command"] for e in _hooks()["hooks"]["SessionStart"] for h in e["hooks"])
    cmd = cmd.replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))
    env = {"PATH": "/usr/bin:/bin", "DEVELOPER_DIR": "/nonexistent",
           "HOME": str(tmp_path), "TMPDIR": str(tmp_path)}
    r = subprocess.run(["sh", "-c", cmd], env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "needs Python" in r.stdout, r.stdout


def test_lp_door_sources_the_uv_library():
    # regression guard: door_need_uv lives in lib/door/door-uv.sh and is NOT defined by
    # door.sh — a wrapper that forgets to source it breaks the private-uv route with
    # "door_need_uv: not found" (caught by the check-code 0.9.0 validator review)
    wrapper = (ROOT / "bin" / "lp-door").read_text(encoding="utf-8")
    assert "lib/door/door-uv.sh" in wrapper
    r = subprocess.run(["sh", "-c",
                        '. "$1/lib/door/door.sh"; . "$1/lib/door/door-uv.sh"; '
                        'command -v door_need_uv >/dev/null && echo LOADED',
                        "sh", str(ROOT)], capture_output=True, text=True, timeout=15)
    assert r.returncode == 0 and "LOADED" in r.stdout, r.stdout + r.stderr
