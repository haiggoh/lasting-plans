"""Version surfaces agree — VERSION, plugin.json, the IMPORTED __version__, CHANGELOG.

2.1.1: __version__ is derived from VERSION at import (it was an rtc-undeclared surface that
--bump-versions never touched; hand bumps drifted at 2.0.6 and 2.0.7)."""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _imported_version(lib_dir):
    out = subprocess.run([sys.executable, "-B", "-c", "import lasting_plans; print(lasting_plans.__version__)"],
                         env=dict(os.environ, PYTHONPATH=lib_dir), capture_output=True, text=True, check=True)
    return out.stdout.strip()


def test_version_surfaces_agree_and_changelog_top_entry_matches():
    version = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
    plugin = json.load(open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8"))
    assert plugin["version"] == version, "plugin.json is %s" % plugin["version"]
    assert _imported_version(os.path.join(ROOT, "lib")) == version
    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    top = re.search(r"^## \[([^\]]+)\]", changelog, re.M)
    assert top and top.group(1) == version, "CHANGELOG top entry is %s, VERSION is %s" % (top and top.group(1), version)


def test_init_holds_no_literal_version():
    init = open(os.path.join(ROOT, "lib", "lasting_plans", "__init__.py"), encoding="utf-8").read()
    assert not re.search(r'__version__\s*=\s*["\']\d', init), "__init__.py must derive __version__ from VERSION"


def test_portable_copy_reports_its_own_version():
    version = open(os.path.join(ROOT, "portable", "VERSION"), encoding="utf-8").read().strip()
    assert _imported_version(os.path.join(ROOT, "portable", "lib")) == version


def test_changelog_headings_are_unique():
    heads = re.findall(r"^## \[([^\]]+)\]", open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read(), re.M)
    dupes = sorted({h for h in heads if heads.count(h) > 1})
    assert heads and not dupes, "CHANGELOG repeats heading(s): %s" % dupes
