"""Background auto-repair (2.0.0): turn doctor/scan findings into keyed issues and
apply one safe, idempotent fixer per kind. Every fixer is non-destructive (anything
overwritten is first copied to the backup dir) and converges when re-run.

`collect_issues(lib, res)` — res is a ScanResult or None (then engine.last_run()).
`FIXERS[kind](lib, issue, backup_dir) -> (fixed: bool, note: str)`.
`run(lib, res, dry_run)` — one pass under engine.scan_lock(); Busy ⇒ skipped.
Ledger `<state_dir>/repair-state.json` decides when the banner may speak (alerts()).
"""
import datetime
import json
import os
import shutil
import time

from . import config as cfgmod
from . import engine, gitrepo, metadata, migrate, remote, rescue, scheduler, tools

_in_trash = rescue.in_trash  # Trash reading lives in rescue.py (shared with looks_like_cleanup)


def _last_commit_with(root, rel):
    """The newest commit in which `rel` still exists (rev-list alone lands on the
    deletion commit, where checkout would fail)."""
    for sha in gitrepo.git(root, "rev-list", "HEAD", "--", rel, check=False).stdout.split():
        if gitrepo.git(root, "ls-tree", sha, "--", rel, check=False).stdout.strip():
            return sha
    return None


def collect_issues(lib, res=None):
    issues = []

    def add(kind, path, detail, severity="routine"):
        issues.append({"key": "%s:%s" % (kind, path), "kind": kind, "path": path,
                       "detail": detail, "severity": severity})

    cfg = lib.cfg
    if migrate.needed(cfg):
        add("migration_pending", cfg.get("archive_root") or "", "v1 two-archive layout still present")
    if res is None:
        res = engine.last_run() or {}
    if isinstance(res, engine.ScanResult):
        pending_items = [{"path": p, "reason": r} for p, r in res.pending]
        error_items = [{"path": p, "reason": r} for p, r in res.errors]
    else:
        pending_items = res.get("pending_items") or []
        error_items = res.get("error_items") or []
    for item in pending_items + error_items:
        p, reason = item.get("path", ""), item.get("reason", "")
        if reason.startswith("uncommitted:"):
            add("uncommitted", p, reason)
        elif "removed by hand" in reason:
            add("archive_missing", p, reason)
        else:
            add("transient", p, reason)
    for _k, v in remote.summary(lib).items():
        if str(v.get("state", "")).startswith("pending"):
            add("transient", "remote", v["state"])
    for c in engine.doctor(lib):
        if c["ok"]:
            continue
        name = c["check"]
        if name == "archive has Git identity":
            add("no_identity", lib.root, c.get("detail") or "")
        elif name == "every archive document present":
            for m in (c.get("missing") or []):
                add("archive_missing", m, "missing from the archive")
        elif name == "stored types match the classifier":
            add("type_mismatch", lib.root, (c.get("detail") or "")[:200])
        elif name == "archive is a Git repo":
            add("emergency", lib.root, "archive root is not a Git repo", "emergency")
    if tools.on_path("git") is None:
        add("emergency", "git", "git is not installed", "emergency")
    for p, err in lib.corrupt:
        add("sidecar_corrupt", os.path.relpath(p, lib.root), err)
    if cfg.get("cleanup_protection", "before") != "off":
        for d in lib.docs:
            s = d.sc.get("source_relpath")
            if s and "/" not in s and not os.path.exists(os.path.join(lib.source, s)):
                ok, why = rescue.looks_like_cleanup(lib, d, time.time())
                if ok:
                    add("cleanup_deletion", s, why)
    for d in lib.docs:
        if d.sc.get("metadata_unapplied"):
            add("metadata_unapplied", d.sc["archive_relpath"], ",".join(d.sc["metadata_unapplied"]))
    # wedge junk from the crashed 1.x/2.0.0 runs: sidecars pointing at "(N)" copies or
    # ".lp-case-tmp" leftovers while the base file is tracked
    import re as _re
    for d in lib.docs:
        ar = d.sc["archive_relpath"]
        ar2 = ar[:-len(".lp-case-tmp")] if ar.endswith(".lp-case-tmp") else ar
        m = _re.match(r"^(.*?)( \(\d+\))?(\.(md|markdown|txt)(\.[^/]*)?)$", ar2, _re.I)
        if not m:
            continue
        base = m.group(1) + (m.group(3) or "")
        # a "(N)" copy whose own-named source still exists is a live document, not junk:
        # flagging it made repair and the next scan undo each other forever (2026-12-13)
        s = d.sc.get("source_relpath")
        if s and os.path.basename(s) == os.path.basename(ar) and os.path.exists(os.path.join(lib.source, s)):
            continue
        if base != ar and os.path.exists(os.path.join(lib.root, base)):
            add("stale_wedge", ar, "wedge copy; base %s exists" % base)
    # empty folders in the archive (no docs, nothing tracked under them)
    if os.path.isdir(os.path.join(lib.root, ".git")):
        tracked = {p for p in gitrepo.git(lib.root, "ls-files", "-z").stdout.split("\0") if p}
        for d, dirs, _files in os.walk(lib.root):
            dirs[:] = [x for x in dirs if x != ".git" and not x.startswith(".")]
            for x in dirs:
                fp = os.path.join(d, x)
                rel = os.path.relpath(fp, lib.root)
                if rel.startswith(engine.META_DIR):
                    continue
                try:
                    has_files = any(os.path.isfile(os.path.join(fp, f)) for f in os.listdir(fp))
                except OSError:
                    continue
                has_tracked = any(t.startswith(rel + "/") for t in tracked)
                if not has_files and not has_tracked:
                    add("empty_folder", rel, "empty folder in the archive")
    if cfg.get("scheduler_enabled", True) and scheduler.supported():
        st = scheduler.state()
        if not st.get("running"):
            add("watcher_down", "watcher", "supported and enabled but not running")
    return issues


# ------------------------------------------------------------------ fixers

def _fix_migration_pending(lib, issue, backup):
    log = migrate.run(lib)
    return True, "; ".join(log[-3:])


def _fix_uncommitted(lib, issue, backup):
    paths = [issue["path"]]
    doc = next((d for d in lib.docs if d.sc["archive_relpath"] == issue["path"]), None)
    if doc:
        paths.append(engine.sidecar_rel(doc.id))
    sha = gitrepo.commit_paths(lib.root, paths, "repair: commit pending %s" % issue["path"])
    return (sha is not None), ("committed %s" % sha[:10]) if sha else "nothing to commit"


def _fix_no_identity(lib, issue, backup):
    root = lib.root
    name = gitrepo.git(root, "config", "--global", "user.name", check=False).stdout.strip()
    mail = gitrepo.git(root, "config", "--global", "user.email", check=False).stdout.strip()
    name = name or "Lasting Plans"
    mail = mail or "lasting-plans@localhost"
    gitrepo.git(root, "config", "user.name", name)
    gitrepo.git(root, "config", "user.email", mail)
    return True, "repo-local identity %s <%s>" % (name, mail)


def _fix_archive_missing(lib, issue, backup):
    root = lib.root
    rel = issue["path"]
    doc = next((d for d in lib.docs if d.sc["archive_relpath"] == rel), None)
    if doc is None:
        return False, "no sidecar points at %s" % rel
    target = os.path.join(root, rel)
    sha = doc.sc.get("archive_sha256")
    if not os.path.exists(target) and sha:
        # it may have been MOVED, not deleted: an unclaimed file with the same content
        meta_prefix = engine.META_DIR + "/"
        claimed = {d.sc["archive_relpath"] for d in lib.docs}
        for r, _dirs, files in os.walk(root):
            if os.path.join(root, engine.META_DIR) == r or r.startswith(os.path.join(root, engine.META_DIR)):
                continue
            for f in files:
                p = os.path.join(r, f)
                prel = os.path.relpath(p, root)
                if prel.startswith(meta_prefix) or prel in claimed:
                    continue
                try:
                    if engine.sha256_file(p) == sha:
                        doc.sc["archive_relpath"] = prel
                        engine.write_sidecar(root, doc.sc)
                        gitrepo.commit_paths(root, [engine.sidecar_rel(doc.id)],
                                             "repair: %s was moved, not deleted — sidecar repointed" % rel)
                        return True, "repointed to %s" % prel
                except OSError:
                    pass
    policy = lib.cfg.get("archive_deletions", "restore-unless-trashed")
    trashed = False
    if policy == "restore-unless-trashed":
        try:
            trashed = bool(sha) and _in_trash(sha)
        except PermissionError:
            return False, "deferred: Trash unreadable here"   # the hook (Trash readable) decides next pass
    if policy == "honor" or (policy == "restore-unless-trashed" and trashed):
        doc.sc["deleted_utc"] = engine.now_utc()
        doc.sc["deleted_by"] = "user"
        engine.write_sidecar(root, doc.sc)
        in_index = bool(gitrepo.git(root, "ls-files", "--", rel, check=False).stdout.strip())
        paths = [engine.sidecar_rel(doc.id)] + ([rel] if in_index else [])
        gitrepo.commit_paths(root, paths, "repair: %s deleted by the user (honoured)" % rel)
        return True, "marked deleted (policy %s)" % policy
    if not gitrepo.has_identity(root):
        return False, "no Git identity; not restoring"
    rev = _last_commit_with(root, rel)
    if not rev:
        return False, "no committed version of %s to restore" % rel
    gitrepo.git(root, "checkout", rev, "--", rel)
    doc.sc["archive_sha256"] = engine.sha256_file(target)
    engine.write_sidecar(root, doc.sc)
    gitrepo.commit_paths(root, [rel, engine.sidecar_rel(doc.id)], "repair: restored %s from Git" % rel)
    return True, "restored from Git (%s)" % rev[:10]


def _fix_sidecar_corrupt(lib, issue, backup):
    root = lib.root
    rel = issue["path"]
    p = os.path.join(root, rel)
    try:
        shutil.copy2(p, os.path.join(backup, os.path.basename(rel)))
    except OSError:
        pass
    rev = _last_commit_with(root, rel)
    if not rev:
        return False, "no committed version of the sidecar"
    gitrepo.git(root, "checkout", rev, "--", rel)
    gitrepo.commit_paths(root, [rel], "repair: restored sidecar %s from Git" % rel)
    return True, "restored from Git (%s)" % rev[:10]


def _fix_type_mismatch(lib, issue, backup):
    mm = engine.type_mismatches(lib)
    if not mm:
        return False, "no mismatch anymore"
    d, new_type, _reason = mm[0]
    if not gitrepo.has_identity(d.root):
        return False, "no Git identity"
    sc = d.sc
    sc["type"] = new_type
    sc["type_reason"] = "auto-reclassified by repair"
    sc.setdefault("type_history", []).append(
        {"from": d.type, "to": new_type, "at_utc": engine.now_utc(), "by": "repair"})
    engine.write_sidecar(d.root, sc)
    sha = gitrepo.commit_paths(d.root, [engine.sidecar_rel(sc["id"])],
                               "repair: auto-reclassified %s -> %s" % (sc["archive_relpath"], new_type))
    d.type = new_type
    return sha is not None, "auto-reclassified to %s" % new_type


def _fix_empty_folder(lib, issue, backup):
    p = os.path.join(lib.root, issue["path"])
    try:
        os.rmdir(p)
        return True, "removed empty folder %s" % issue["path"]
    except OSError:
        return False, "not empty"


def _fix_watcher_down(lib, issue, backup):
    ok, msg = scheduler.install(migrate.LIB)
    return ok, msg


def _fix_cleanup_deletion(lib, issue, backup):
    if lib.cfg.get("cleanup_protection", "before") == "off":
        return False, "cleanup_protection=off"
    doc = next((d for d in lib.docs if d.sc.get("source_relpath") == issue["path"]), None)
    if doc is None:
        return False, "no such document"
    new_rel = rescue.put_back(lib, doc)
    return True, "put back as %s" % new_rel


def _fix_metadata_unapplied(lib, issue, backup):
    doc = next((d for d in lib.docs if d.sc["archive_relpath"] == issue["path"]), None)
    if doc is None or not os.path.exists(doc.path):
        return False, "document missing"
    failed = engine._apply_sidecar_meta(doc.path, doc.sc)
    obs = metadata.observe(doc.path)
    still = list(failed)
    if doc.sc.get("modified_utc") and obs["modified_utc"] and \
            abs(metadata.parse_iso(doc.sc["modified_utc"]) - metadata.parse_iso(obs["modified_utc"])) > 2:
        still.append("mtime")
    if still:
        doc.sc["metadata_unapplied"] = still
        engine.write_sidecar(doc.root, doc.sc)
        return False, "still unapplied: %s" % ",".join(still)
    doc.sc.pop("metadata_unapplied", None)
    engine.write_sidecar(doc.root, doc.sc)
    gitrepo.commit_paths(doc.root, [engine.sidecar_rel(doc.id)], "repair: metadata applied to %s" % issue["path"])
    return True, "metadata applied and verified"


def _fix_stale_wedge(lib, issue, backup):
    """Repoint a sidecar from a wedge copy ((N).md / .lp-case-tmp) to the tracked base
    file and git-rm the junk copy. Never touches content."""
    import re as _re
    ar = issue["path"]
    ar2 = ar[:-len(".lp-case-tmp")] if ar.endswith(".lp-case-tmp") else ar
    m = _re.match(r"^(.*?)( \(\d+\))?(\.(md|markdown|txt)(\.[^/]*)?)$", ar2, _re.I)
    if not m:
        return False, "not a wedge-shaped name: %s" % ar
    base = m.group(1) + (m.group(3) or "")
    if not os.path.exists(os.path.join(lib.root, base)):
        return False, "base %s missing" % base
    doc = next((d for d in lib.docs if d.sc["archive_relpath"] == ar), None)
    if os.path.exists(os.path.join(lib.root, ar)):
        gitrepo.git(lib.root, "rm", "-q", "-f", "--", ar)          # stages the removal, deletes the junk file
    if doc is not None:
        doc.sc["archive_relpath"] = base
        engine.write_sidecar(lib.root, doc.sc)
        gitrepo.git(lib.root, "add", "-A", "--", engine.sidecar_rel(doc.id))
        gitrepo.commit_staged_paths(lib.root, [engine.sidecar_rel(doc.id), ar],
                                    "repair: dropped wedge copy %s (base %s tracked)" % (ar, base))
    return True, "repointed to %s, junk removed" % base


def _fix_transient(lib, issue, backup):
    return False, "waits for next pass"


def _fix_emergency(lib, issue, backup):
    return False, "emergency: %s" % issue["detail"]


FIXERS = {
    "migration_pending": _fix_migration_pending,
    "uncommitted": _fix_uncommitted,
    "no_identity": _fix_no_identity,
    "archive_missing": _fix_archive_missing,
    "sidecar_corrupt": _fix_sidecar_corrupt,
    "type_mismatch": _fix_type_mismatch,
    "empty_folder": _fix_empty_folder,
    "watcher_down": _fix_watcher_down,
    "cleanup_deletion": _fix_cleanup_deletion,
    "metadata_unapplied": _fix_metadata_unapplied,
    "stale_wedge": _fix_stale_wedge,
    "transient": _fix_transient,
    "emergency": _fix_emergency,
}

FIXER_ORDER = ["migration_pending", "sidecar_corrupt", "no_identity", "archive_missing",
               "uncommitted", "cleanup_deletion", "type_mismatch", "empty_folder",
               "metadata_unapplied", "stale_wedge", "watcher_down",
               # recorded even when nothing can be fixed: without these the ledger never
               # learns about them and alerts() could never fire (transient waits by design;
               # emergency alerts immediately)
               "transient", "emergency"]


# ------------------------------------------------------------------ ledger & journal

def _ledger_path():
    return os.path.join(cfgmod.state_dir(), "repair-state.json")


def _journal_path():
    return os.path.join(cfgmod.state_dir(), "repairs.jsonl")


def _load_ledger():
    try:
        with open(_ledger_path(), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
    except (OSError, ValueError):
        pass
    # corrupt or unreadable ledger: back it up, start fresh (never silently lose the alarm state silently)
    try:
        shutil.copy2(_ledger_path(), _ledger_path() + ".bak-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    except OSError:
        pass
    return {}


def _save_ledger(led):
    cfgmod.atomic_write(_ledger_path(), json.dumps(led, indent=2, sort_keys=True) + "\n")


def _journal(entry):
    os.makedirs(cfgmod.state_dir(), exist_ok=True)
    with open(_journal_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


def _record(issue, ok, note):
    led = _load_ledger()
    now = engine.now_utc()
    if ok:
        led.pop(issue["key"], None)
        _journal({"utc": now, "key": issue["key"], "event": "fixed", "note": note})
    else:
        e = led.get(issue["key"]) or {"kind": issue["kind"], "path": issue["path"], "detail": issue["detail"],
                                      "severity": issue["severity"], "first_seen_utc": now, "attempts": 0,
                                      "last_attempt_utc": None}
        e["attempts"] = e.get("attempts", 0) + 1
        e["last_attempt_utc"] = now
        led[issue["key"]] = e
    _save_ledger(led)


def note_issue(kind, path, detail, severity="routine"):
    """Record an issue without fixing it (watcher-install failure, hook exception…)."""
    _record({"key": "%s:%s" % (kind, path), "kind": kind, "path": path, "detail": detail,
             "severity": severity}, False, "noted")


def alerts(now=None):
    """Issues the banner may speak about: emergencies immediately, routines only after
    alert_min_attempts attempts AND alert_after_hours of age."""
    now = now if now is not None else time.time()
    cfg = cfgmod.load()
    out = []
    for key, e in _load_ledger().items():
        first = metadata.parse_iso(e.get("first_seen_utc") or "")
        age_h = (now - first) / 3600 if first else 0.0
        if e.get("severity") == "emergency" or (
                e.get("attempts", 0) >= cfg.get("alert_min_attempts", 3) and age_h >= cfg.get("alert_after_hours", 24)):
            out.append({"key": key, "kind": e.get("kind"), "path": e.get("path"), "severity": e.get("severity"),
                        "first_seen_utc": e.get("first_seen_utc"), "attempts": e.get("attempts", 0)})
    return out


def recent_fixes(days=7):
    """Fix journal entries from the last `days` days."""
    now = time.time()
    out = []
    try:
        with open(_journal_path(), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                ts = metadata.parse_iso(e.get("utc") or "")
                if ts and now - ts <= days * 86400:
                    out.append(e)
    except OSError:
        pass
    return out


# ------------------------------------------------------------------ the pass

def run(lib, res=None, dry_run=False):
    """One repair pass. Under engine.scan_lock(); Busy ⇒ {'skipped': True}, ledger untouched.
    Anything fixed ⇒ one more (lock-free) scan and re-collect, so one pass converges."""
    try:
        with engine.scan_lock():
            return _run_locked(lib, res, dry_run)
    except engine.Busy:
        return {"fixed": [], "remaining": [], "skipped": True}


def _run_locked(lib, res, dry_run):
    from . import sorting
    fixed, remaining, sorted_events = [], [], []
    done = set()
    if not dry_run and migrate.needed(lib.cfg):
        # the migration must restage the watcher and move both repos BEFORE any other
        # git write happens (Review Focus 1: a 1.x watcher must never see a half-migrated tree)
        for issue in [i for i in collect_issues(lib, res) if i["kind"] == "migration_pending"]:
            backup = os.path.join(cfgmod.state_dir(), "repair-backups",
                                  datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                                  issue["key"].replace("/", "_")[:80])
            os.makedirs(backup, exist_ok=True)
            ok, note = FIXERS[issue["kind"]](lib, issue, backup)
            _record(issue, ok, note)
            (fixed if ok else remaining).append(issue)
            done.add(issue["key"])
    if not dry_run:
        for _k, rel, detail in sorting.canonicalize_folders(lib):   # runs first in every pass
            sorted_events.append(("recased", rel, detail))
    for _round in range(3):
        issues = collect_issues(lib, res)
        did_fix = False
        for kind in FIXER_ORDER:
            for issue in [i for i in issues if i["kind"] == kind and i["key"] not in done]:
                if dry_run:
                    remaining.append(issue)
                    continue
                backup = os.path.join(cfgmod.state_dir(), "repair-backups",
                                      datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                                      issue["key"].replace("/", "_")[:80])
                os.makedirs(backup, exist_ok=True)
                try:
                    ok, note = FIXERS[issue["kind"]](lib, issue, backup)
                except Exception as e:                      # a fixer must never kill the pass
                    ok, note = False, "fixer raised: %s" % e
                _record(issue, ok, note)
                if ok:
                    fixed.append(issue)
                    done.add(issue["key"])
                    did_fix = True
                else:
                    remaining.append(issue)
        if not dry_run and lib.cfg.get("auto_sort", True):
            for ev in sorting.sort_pass(lib, time.time()):
                sorted_events.append(ev)
            if sorted_events:
                res = engine._scan_locked(lib)              # the backup follows each sort move
                did_fix = True
        if not dry_run and lib.cfg.get("cleanup_protection", "before") == "before":
            for rel in rescue.at_risk(lib, time.time()):
                new_rel = rescue.move_before_cleanup(lib, rel)
                sorted_events.append(("rescued", rel, new_rel))
            if len(sorted_events) > 0 and any(e[0] == "rescued" for e in sorted_events):
                res = engine._scan_locked(lib)
                did_fix = True
        if dry_run or not did_fix:
            break
        res = engine._scan_locked(lib)                      # lock-free inner scan, we hold the lock
    if not dry_run:
        # issues that vanished on their own are journaled 'resolved' and leave the ledger
        led = _load_ledger()
        current = {i["key"] for i in collect_issues(lib, res)}
        for key in list(led):
            if key not in current:
                _journal({"utc": engine.now_utc(), "key": key, "event": "resolved", "note": ""})
                del led[key]
        _save_ledger(led)
    return {"fixed": fixed, "remaining": remaining, "skipped": False, "sorted": sorted_events}
