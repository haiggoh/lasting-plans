"""Lasting Plans — keep Claude Code plans and playbooks out of the retention sweep."""
import os


def _read_version():
    # VERSION sits two levels above the package in every layout: the repo, portable/, and the
    # watcher's staged copy (scheduler.stage_code writes <dest>/VERSION beside <dest>/lib/).
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "VERSION")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip() or "0+unknown"
    except OSError:
        return "0+unknown"  # a stage without VERSION: the session hook sees a mismatch and re-stages


__version__ = _read_version()
PREFIX = "📜 Lasting Plans"
