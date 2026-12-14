"""`lasting-plans` — CLI and flat TTY menu over the one engine.

Exit codes: 0 ok · 1 error · 2 usage · 3 not found · 4 ambiguous · 5 pending/unhealthy.
"""
import argparse
import json
import os
import shlex
import sys
import time

from . import PREFIX, __version__
from . import config as cfgmod
from . import engine, gitrepo, library, metadata, remote, scheduler, waypoints

LIB_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ENV_HELP = """environment:
  CLAUDE_CONFIG_DIR           Claude Code config dir (source = <it>/plans unless plansDirectory is set)
  LASTING_PLANS_CONFIG_DIR    settings location   (default ~/.config/lasting-plans)
  LASTING_PLANS_STATE_DIR     lock, last-run, log (default ~/.local/state/lasting-plans)
  LASTING_PLANS_SETTLE_SECONDS  a file must be unchanged this long before import (default 2)

exit codes: 0 ok, 1 error, 2 usage, 3 not found, 4 ambiguous id, 5 pending/unhealthy"""


def out(args, human, data):
    if getattr(args, "json", False):
        print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    else:
        print(human)


def _one(lib, ref):
    m = lib.resolve(ref)
    if not m:
        print("%s: no document matches %r" % (PREFIX, ref), file=sys.stderr)
        sys.exit(3)
    if len(m) > 1:
        print("%s: %r is ambiguous (%d matches):" % (PREFIX, ref, len(m)), file=sys.stderr)
        for d in m[:10]:
            print("  %s  %s" % (d.id, d.sc["archive_relpath"]), file=sys.stderr)
        sys.exit(4)
    return m[0]


# ------------------------------------------------------------------ commands

def cmd_status(args):
    lib = engine.Library()
    st = engine.status(lib)
    st["scheduler"] = scheduler.state()
    lr = st["last_run"] or {}
    sch = st["scheduler"]
    watch = ("running (pid %s)" % sch["pid"]) if sch.get("running") else ("installed, not running" if sch.get("installed") else "not installed")
    lines = [
        "%s %s" % (PREFIX, __version__),
        "  source (swept by Claude Code): %s — %d document(s)" % (st["source"], st["source_files"]),
        "  archive: %s — %d document(s) (%d plan, %d playbook)" % (
            st["archive"], sum(st["counts"].values()), st["counts"].get("plan", 0), st["counts"].get("playbook", 0)),
        "  kept after the source copy was swept: %d" % st["kept_after_source_gone"],
        "  watcher: %s" % watch,
        "  last scan: %s" % (lr.get("finished_utc") or "never"),
    ]
    rs = remote.summary(lib)
    st["remote"] = rs
    if all(v["state"] == "off" for v in rs.values()):
        lines.append("  remote backup: off (local Git only — not an off-machine copy)")
    else:
        for k, v in rs.items():
            when = (" at %s, %s" % ((v.get("last_pushed_sha") or "")[:10], v.get("pushed_utc"))) if v.get("pushed_utc") else ""
            lines.append("  remote %-9s %s%s%s" % (k + ":", v["state"], when,
                         (" (%s push)" % v["mode"]) if v.get("mode") else ""))

    # Waypoints integration diagnostics
    wp_diag = waypoints.get_waypoints_diagnostics()
    st["waypoints"] = wp_diag
    if wp_diag["live_available"]:
        lines.append("  waypoints: live %d (contract %d), archive %d (contract %s)" % (
            wp_diag["live_count"], wp_diag["live_contract"],
            wp_diag["archive_count"], wp_diag["archive_contract"] or "n/a"))
    else:
        lines.append("  waypoints: integration unavailable (%s)" % (
            "waypoints core not found" if not wp_diag["core_module_available"] else "invalid contract"))

    bad = False
    if st["unprotected"]:
        bad = True
        lines.append("  ⚠ NOT protected yet: %d source document(s) — run `lasting-plans sync`" % len(st["unprotected"]))
        lines += ["      %s" % p for p in st["unprotected"][:5]]
    if lr.get("pending"):
        bad = True
        lines.append("  ⚠ pending from last scan: %d (see `lasting-plans doctor`)" % lr["pending"])
    if st["corrupt_sidecars"]:
        bad = True
        lines.append("  ⚠ corrupt sidecar(s): %d" % len(st["corrupt_sidecars"]))
    if any(v["state"].startswith("pending") for v in rs.values()):
        bad = True
        lines.append("  ⚠ remote push pending — `lasting-plans remote status --verify`")
    if not bad:
        lines.append("  ✓ every source document has a lasting copy")
    from . import repair as _repair
    n_fixed = len(_repair.recent_fixes(7))
    if n_fixed > 0:
        lines.append("  ✓ auto-repaired %d issue(s) in the last 7 days" % n_fixed)
    out(args, "\n".join(lines), st)
    return 5 if bad else 0


def cmd_sync(args):
    lib = engine.Library()
    try:
        res = engine.scan(lib)
    except engine.Busy:
        print("%s: another scan is running; try again in a moment" % PREFIX, file=sys.stderr)
        return 5
    except gitrepo.GitError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 1
    lines = ["%s sync: %d change(s)" % (PREFIX, len(res.events))]
    counts = {}
    for e in res.events:
        counts[e[0]] = counts.get(e[0], 0) + 1
    if counts:
        lines.append("  " + ", ".join("%s %d" % kv for kv in sorted(counts.items())))
    for e in res.events[: (None if args.verbose else 15)]:
        lines.append("  %-12s %s%s" % (e[0], e[2], ("  (" + e[3] + ")") if e[3] else ""))
    if not args.verbose and len(res.events) > 15:
        lines.append("  … %d more (use -v)" % (len(res.events) - 15))
    for p, r in res.pending:
        lines.append("  ⏳ %s — %s" % (p, r))
    for p, r in res.errors:
        lines.append("  ✗ %s — %s" % (p, r))
    data = res.as_json()
    pushes = [] if getattr(args, "no_push", False) else remote.auto_push(lib)
    for kind, ok, detail in pushes:
        lines.append("  %s remote %s: %s" % ("☁" if ok else "⏳", kind, detail))
    data["remote"] = [{"kind": k, "ok": ok, "detail": d} for k, ok, d in pushes]
    out(args, "\n".join(lines), data)
    return 5 if (res.pending or res.errors or any(not ok for _, ok, _ in pushes)) else 0


def _doc_line(d, src):
    j = d.as_json(src)
    flag = "" if j.get("source_present", True) else "  [source swept]"
    created = (j.get("created_utc") or "unknown")[:10]
    return "%s  %-8s %s  %s%s" % (d.id, d.type, created, d.sc["archive_relpath"], flag)


def cmd_list(args):
    lib = engine.Library()
    docs = sorted(lib.docs, key=lambda d: d.sc["archive_relpath"].lower())
    if args.type:
        docs = [d for d in docs if d.type == args.type]
    if args.label:
        docs = [d for d in docs if all(x in library.labels_of(d) for x in args.label)]
    if args.group_by:
        groups = library.grouped(docs, args.group_by)
        lines = []
        for k, ds in groups:
            lines.append("%s  (%d)" % (k, len(ds)))
            shown = ds if args.limit == 0 else ds[: args.limit]
            lines += ["  " + _doc_line(d, lib.source) for d in shown]
            if len(shown) < len(ds):
                lines.append("  … %d more in %s (--limit 0 shows all)" % (len(ds) - len(shown), k))
        out(args, "\n".join(lines) or "%s: no documents" % PREFIX,
            {"group_by": args.group_by, "groups": [{"key": k, "count": len(ds), "ids": [d.id for d in ds]} for k, ds in groups]})
        return 0
    total = len(docs)
    page = docs[args.offset: args.offset + args.limit] if args.limit else docs[args.offset:]
    human = "\n".join([_doc_line(d, lib.source) for d in page] +
                      (["… showing %d-%d of %d (--offset/--limit)" % (args.offset + 1, args.offset + len(page), total)]
                       if len(page) < total else []))
    out(args, human or "%s: no documents yet — run `lasting-plans sync`" % PREFIX,
        {"total": total, "offset": args.offset, "items": [d.as_json(lib.source) for d in page]})
    return 0


def cmd_show(args):
    lib = engine.Library()
    d = _one(lib, args.ref)
    j = d.as_json(lib.source)
    text = ""
    if os.path.exists(d.path):
        with open(d.path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    if args.rev:
        try:
            sha = library.resolve_rev(d, args.rev)
            text = library.text_at(d, sha)
        except LookupError as e:
            print("%s: %s" % (PREFIX, e), file=sys.stderr)
            return 3
        j["shown_revision"] = sha
    j.update(activity=library.activity(d), labels=library.labels_of(d))
    a = j["activity"]
    j["dates"] = "created %s (%s) · first seen %s · last content edit %s" % (
        (a["created"] or "unknown")[:16], a["created_source"], (a["first_seen"] or "?")[:16], (a["last_content_edit"] or "?")[:16])
    j["updates"] = "%d content revision(s), %d update(s), %.2f per 30 days" % (a["content_revisions"], a["updates"], a["updates_per_30d"])

    # Waypoints integration: find linked waypoints
    wp_links = waypoints.get_linked_waypoints_for_doc(d)
    if wp_links["live"] or wp_links["archive"]:
        wp_lines = []
        for wp in wp_links["live"]:
            wp_lines.append("  %s  %s" % (waypoints.format_waypoint_badge(wp), wp["title"][:80]))
        for wp in wp_links["archive"]:
            wp_lines.append("  %s  %s" % (waypoints.format_waypoint_badge(wp), wp["title"][:80]))
        if wp_lines:
            j["waypoint_links"] = wp_lines

    meta = "\n".join("  %-18s %s" % (k, j[k]) for k in (
        "id", "type", "type_reason", "archive_path", "source_relpath", "source_present", "dates",
        "updates", "tags", "labels", "shown_revision", "waypoint_links") if j.get(k) not in (None, [], ""))
    if args.full:
        body = text
    else:
        lines = text.splitlines()
        body = "\n".join(lines[: args.lines]) + ("\n… %d more line(s) (--full)" % (len(lines) - args.lines) if len(lines) > args.lines else "")
    j["content"] = text if args.full else None
    out(args, "%s\n%s\n\n%s" % (PREFIX, meta, body), j)
    return 0


def cmd_search(args):
    lib = engine.Library()
    if args.history:
        hits = library.search_history(lib, args.query, regex=args.regex, limit=args.limit + args.offset)[args.offset:]
        if not hits:
            out(args, "%s: %r never appeared in any revision" % (PREFIX, args.query), {"hits": []})
            return 3
        lines = []
        for h in hits:
            lines.append("%s  %s  %s" % (h["id"] or "(untracked)", h["path"], "in current text" if h["in_current"] else "ONLY in older revisions"))
            lines += ["    %s  %s  %s" % (c["sha"][:10], c["date"][:10], c["subject"][:70]) for c in h["commits"][:5]]
        out(args, "\n".join(lines), {"hits": hits})
    else:
        hits = engine.search(lib, args.query, regex=args.regex, limit=args.limit + args.offset)[args.offset:]
        if not hits:
            out(args, "%s: no match for %r in %d document(s)" % (PREFIX, args.query, len(lib.docs)), {"hits": []})
            return 3
        lines = []
        for h in hits:
            lines.append("%s  %s  (%d match%s%s)" % (h["id"], h["path"], h["matches"], "" if h["matches"] == 1 else "es",
                                                    ", name" if h["name_match"] else ""))
            lines += ["    … %s …" % s for s in h["snippets"]]
        out(args, "\n".join(lines), {"hits": hits})

    # Save search if --save-as provided
    if getattr(args, "save_as", None):
        cfg = cfgmod.load()
        searches = cfg.get("saved_searches", {})
        if args.save_as in searches:
            print("%s: search %r already exists; delete first or use different name" % (PREFIX, args.save_as), file=sys.stderr)
            return 2
        searches[args.save_as] = {
            "query": args.query,
            "regex": args.regex,
            "history": args.history,
        }
        cfg["saved_searches"] = searches
        cfgmod.save(cfg)
        print("%s: saved search %r" % (PREFIX, args.save_as))
    return 0


def cmd_history(args):
    lib = engine.Library()
    d = _one(lib, args.ref)
    h = engine.history(d)
    nums = {r["sha"]: r["n"] for r in library.revisions(d)}
    for x in h:
        x["revision"] = nums.get(x["sha"])
    out(args, "\n".join("%s  %s  %-8s %-4s %s" % (x["sha"][:10], x["date"][:19], x["kind"],
                                                  ("r%d" % x["revision"]) if x["revision"] else "", x["subject"]) for x in h) or "no history",
        {"id": d.id, "history": h})
    return 0


def cmd_diff(args):
    lib = engine.Library()
    d = _one(lib, args.ref)
    try:
        a = library.resolve_rev(d, args.rev_a) if args.rev_a else None
        b = library.resolve_rev(d, args.rev_b) if args.rev_b else None
    except LookupError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 3
    text = engine.diff(d, a, b)
    out(args, text or "%s: no differences" % PREFIX, {"id": d.id, "diff": text})
    return 0


def cmd_meta(args):
    lib = engine.Library()
    d = _one(lib, args.ref)
    if args.apply:
        failed = engine.apply_metadata(d)
        sha = None
    else:
        if not (args.created or args.modified or args.tag):
            print("usage: lasting-plans meta REF [--created DATE] [--modified DATE] [--tag T] | --apply", file=sys.stderr)
            return 2
        failed, sha = engine.set_metadata(d, args.created, args.modified, args.tag)
    msg = "%s: metadata %s for %s" % (PREFIX, "applied" if args.apply else "recorded", d.sc["archive_relpath"])
    if failed:
        msg += "\n  could not apply to the file: %s (kept in the sidecar)" % ", ".join(failed)
    out(args, msg, {"id": d.id, "unapplied": failed, "commit": sha})
    return 5 if failed else 0


def cmd_reclassify(args):
    lib = engine.Library()
    if not args.ref:
        mm = engine.type_mismatches(lib)
        human = "\n".join(["%s: %d document(s) the classifier would file differently" % (PREFIX, len(mm))] +
                          ["  %s  %s -> %s  %s  (%s)" % (d.id, d.type, k, d.sc["archive_relpath"], r) for d, k, r in mm])
        out(args, human, {"mismatches": [{"id": d.id, "type": d.type, "suggested": k, "reason": r,
                                          "path": d.sc["archive_relpath"]} for d, k, r in mm]})
        return 0
    d = _one(lib, args.ref)
    if not args.type:
        print("usage: lasting-plans reclassify REF {plan,playbook}", file=sys.stderr)
        return 2
    try:
        sha = engine.reclassify(lib, d, args.type)
    except ValueError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 2
    except engine.Busy:
        print("%s: a scan is running; try again in a moment" % PREFIX, file=sys.stderr)
        return 5
    out(args, "%s: %s is now a %s (label only — the file stays at %s)\n  commit: %s" % (
        PREFIX, d.id, args.type, d.sc["archive_relpath"], (sha or "none")[:10]),
        {"id": d.id, "type": args.type, "path": d.sc["archive_relpath"], "commit": sha})
    return 0


def cmd_recover_dates(args):
    from . import recover
    lib = engine.Library()
    try:
        start = metadata.parse_iso(args.since)
        end = metadata.parse_iso(args.until) if args.until else start + 86400
    except ValueError as e:
        print("%s: bad date: %s" % (PREFIX, e), file=sys.stderr)
        return 2
    mtimes = recover.load_mtimes(args.mtimes) if args.mtimes else {}
    changes = recover.plan(lib, start, end, mtimes)
    lines = ["%s recover-dates: %d document(s) with a recorded creation date in [%s, %s) or none%s" % (
        PREFIX, len(changes), metadata.utc_iso(start), metadata.utc_iso(end), "" if args.apply else " — DRY RUN, nothing written")]
    for ch in changes[: None if args.verbose else 20]:
        sc = ch["doc"].sc
        lines.append("  %s  %s" % (ch["doc"].id, sc["archive_relpath"]))
        if ch["created"]:
            lines.append("      created  %s -> %s  (%s)" % ((sc.get("created_utc") or "unknown")[:16], metadata.utc_iso(ch["created"][0])[:16], ch["created"][1]))
        if ch["modified"]:
            lines.append("      modified %s -> %s  (%s)" % ((sc.get("modified_utc") or "unknown")[:16], metadata.utc_iso(ch["modified"][0])[:16], ch["modified"][1]))
    if not args.verbose and len(changes) > 20:
        lines.append("  … %d more (-v)" % (len(changes) - 20))
    data = {"changes": [{"id": c["doc"].id, "path": c["doc"].sc["archive_relpath"],
                         "created": c["created"] and {"utc": metadata.utc_iso(c["created"][0]), "evidence": c["created"][1]},
                         "modified": c["modified"] and {"utc": metadata.utc_iso(c["modified"][0]), "evidence": c["modified"][1]}}
                        for c in changes]}
    if args.apply and changes:
        if not args.reason:
            print("%s: --apply needs --reason \"what lost the dates\" (it is recorded in every sidecar)" % PREFIX, file=sys.stderr)
            return 2
        shas, failed = recover.apply(changes, args.reason)
        lines.append("  recorded; commits: %s" % ", ".join("%s %s" % (os.path.basename(r), (s or "none")[:10]) for r, s in shas.items()))
        for rel, bad in failed:
            lines.append("  ⚠ %s: could not apply %s to the file (kept in the sidecar)" % (rel, ", ".join(bad)))
        data.update(commits=shas, unapplied=failed)
    out(args, "\n".join(lines), data)
    return 0


def cmd_remote(args):
    lib = engine.Library()
    if args.archive in ("plan", "playbook"):
        print("%s: note: the plan/playbook kind argument is legacy and ignored — there is one archive now"
              % PREFIX, file=sys.stderr)
    url_arg = args.url or (args.archive if args.archive not in (None, "all", "plan", "playbook") else None)
    if args.action == "status":
        rs = remote.summary(lib, verify=args.verify)
        v = rs[remote.KIND]
        lines = ["%s remote%s" % (PREFIX, "" if args.verify else " (last verified push; --verify asks the remote)")]
        lines.append("  %s" % v["state"])
        for f in ("url", "mode", "privacy", "local_head", "last_pushed_sha", "pushed_utc", "remote_tip",
                  "unpushed_commits", "last_error", "verify_error"):
            if v.get(f):
                lines.append("      %-16s %s" % (f, v[f]))
        out(args, "\n".join(lines), rs)
        return 5 if v["state"].startswith(("pending", "unknown")) else 0
    if args.action == "set":
        if not url_arg:
            print("usage: lasting-plans remote set URL [--confirm-private]   (legacy: remote set plan URL)", file=sys.stderr)
            return 2
        verdict, detail = remote.configure(lib, args.archive, url_arg, args.confirm_private)
        print("%s: archive -> %s (%s: %s). Nothing pushed yet; `lasting-plans remote push`." % (
            PREFIX, remote._redact(url_arg), verdict, detail))
        return 0
    if args.action == "create-github":
        if not url_arg or "/" not in url_arg:
            print("usage: lasting-plans remote create-github OWNER/NAME", file=sys.stderr)
            return 2
        owner, _, name = url_arg.partition("/")
        u, how = remote.create_github(owner, name)
        remote.configure(lib, args.archive, u)
        print("%s: %s %s, set as the archive's remote. Nothing pushed yet." % (PREFIX, url_arg, how))
        return 0
    if args.action == "off":
        remote.disable(lib, args.archive)
        print("%s: remote off; the local archive is untouched, nothing deleted remotely" % PREFIX)
        return 0
    if args.action == "push":
        if not remote.url(lib.cfg):
            print("%s: no remote configured" % PREFIX, file=sys.stderr)
            return 1
        ok, detail = remote.push(lib)
        print("%s: %s — %s" % (PREFIX, "☁ verified" if ok else "⏳ PENDING", detail))
        return 0 if ok else 5
    if args.action == "clone":
        if not url_arg:
            print("usage: lasting-plans remote clone URL [--confirm-private]", file=sys.stderr)
            return 2
        n, unapplied = remote.clone(lib, args.archive, url_arg, args.confirm_private)
        print("%s: cloned %d document(s) into %s; dates/tags re-applied%s" % (
            PREFIX, n, lib.root, (" except %d file(s) — see `meta --apply`" % len(unapplied)) if unapplied else ""))
        return 0
    return 2


def cmd_label(args):
    lib = engine.Library()
    if not args.ref:
        labels = library.all_labels(lib)
        out(args, "\n".join("  %-30s %d" % kv for kv in labels) or "%s: no labels yet" % PREFIX,
            {"labels": [{"label": k, "count": n} for k, n in labels]})
        return 0
    d = _one(lib, args.ref)
    try:
        sha = library.set_labels(d, args.add or [], args.remove or [])
    except ValueError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 2
    out(args, "%s: %s labels: %s" % (PREFIX, d.id, ", ".join(library.labels_of(d)) or "(none)"),
        {"id": d.id, "labels": library.labels_of(d), "commit": sha})
    return 0


def cmd_doctor(args):
    lib = engine.Library()
    checks = engine.doctor(lib)
    sch = scheduler.state()
    checks.append({"check": "watcher running (launchd)", "ok": bool(sch.get("running")),
                   "detail": "" if sch.get("supported") else "unsupported here — run `lasting-plans watch`"})
    lr = engine.last_run() or {}
    for p in lr.get("pending_items", []) + lr.get("error_items", []):
        checks.append({"check": "last scan: %s" % p["path"], "ok": False, "detail": p["reason"]})
    human = "\n".join(["%s doctor" % PREFIX] + ["  %s %s%s" % ("ℹ" if c.get("note") else "✓" if c["ok"] else "✗", c["check"], ("  — " + c["detail"]) if c["detail"] and not c["ok"] else "") for c in checks])
    # auto-repair section: last pass, remaining with first-seen/attempts, fixes in the last 7 days
    from . import repair
    led = repair._load_ledger()
    fixes = repair.recent_fixes(7)
    human += "\n%s auto-repair" % PREFIX
    human += "\n  last run: %s" % (lr.get("finished_utc") or "never")
    if led:
        for key, e in sorted(led.items()):
            human += "\n  remaining: %s (%s, first seen %s, %d attempt(s))" % (
                key, e.get("severity"), (e.get("first_seen_utc") or "?")[:10], e.get("attempts", 0))
    else:
        human += "\n  remaining: none"
    human += "\n  fixed in the last 7 days: %d" % len(fixes)
    for e in fixes[-10:]:
        human += "\n    %s  %s  %s" % ((e.get("utc") or "")[:10], e.get("event"), e.get("key"))
    out(args, human, {"checks": checks, "auto_repair": {"remaining": led, "recent_fixes": fixes}})
    return 0 if all(c["ok"] for c in checks) else 5


def cmd_repair(args):
    """Run one background repair pass now (what the watcher/hook do automatically)."""
    from . import repair
    lib = engine.Library()
    res = engine.scan(lib) if not args.dry_run else None
    result = repair.run(lib, res, dry_run=args.dry_run)
    lines = ["%s repair%s: %d fixed, %d remaining%s" % (
        PREFIX, " (dry run)" if args.dry_run else "", len(result["fixed"]), len(result["remaining"]),
        ", skipped (another scan holds the lock)" if result["skipped"] else "")]
    for iss in result["fixed"]:
        lines.append("  ✓ %s — %s" % (iss["key"], iss.get("detail", "")))
    for iss in result["remaining"]:
        lines.append("  ⏳ %s — %s" % (iss["key"], iss.get("detail", "")))
    for ev in result.get("sorted", []):
        lines.append("  → %s %s -> %s" % ev)
    data = {"fixed": result["fixed"], "remaining": result["remaining"], "skipped": result["skipped"],
            "sorted": result.get("sorted", [])}
    out(args, "\n".join(lines), data)
    if result["skipped"]:
        return 5
    return 0 if not result["remaining"] else 5


def cmd_behaviour(args):
    """Behaviour settings (the opt-outs). TTY: numbered interactive rows; off TTY: print the table."""
    cfg = cfgmod.load()
    rows = list(cfgmod.BEHAVIOUR_SETTINGS)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        lines = ["%s behaviour settings:" % PREFIX]
        for key, label, choices, expl in rows:
            lines.append("  %-46s %-24s %s" % (label, json.dumps(cfg.get(key)), (choices and " / ".join(c[0] if isinstance(c, tuple) else c for c in choices)) or ""))
            if expl:
                lines.append("      %s" % expl)
        out(args, "\n".join(lines), {"behaviour": {k: cfg.get(k) for k, _l, _c, _e in rows}})
        return 0
    from . import rescue
    while True:
        print()
        for i, (key, label, _choices, expl) in enumerate(rows, 1):
            extra = ""
            if key == "cleanup_protection":
                n = rescue.cleanup_period_days()
                extra = "  (Claude Code deletes top-level plans after %d days; protected at min(%d, 30) − %d)" % (
                    n, n, rescue.MARGIN_DAYS)
            print("  %2d) %-46s %s%s" % (i, label, json.dumps(cfg.get(key)), extra))
            if expl:
                print("      %s" % expl)
        print("   b) back   q) quit")
        try:
            c = input("%s > " % PREFIX).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if c.lower() in ("q", "quit", ""):
            return 0
        if c.lower() == "b":
            return 0
        if not c.isdigit() or not 1 <= int(c) <= len(rows):
            print("pick 1-%d, b or q" % len(rows))
            continue
        key, label, choices, expl = rows[int(c) - 1]
        try:
            if choices == ["on", "off"]:
                new = not bool(cfg.get(key, True))
                v = cfgmod.parse_value(key, "on" if new else "off")
            elif choices == ["int"]:
                raw = input("  %s (integer): " % label).strip()
                v = cfgmod.parse_value(key, raw)
            else:
                for j, ch in enumerate(choices, 1):
                    val, desc = ch if isinstance(ch, tuple) else (ch, "")
                    print("    %d) %s  %s" % (j, val, desc))
                pick = input("  pick: ").strip()
                if not pick.isdigit() or not 1 <= int(pick) <= len(choices):
                    print("  invalid pick — nothing written")
                    continue
                val = choices[int(pick) - 1]
                v = cfgmod.parse_value(key, val[0] if isinstance(val, tuple) else val)
        except cfgmod.ConfigError as e:
            print("  invalid: %s — nothing written" % e)
            continue
        trial = dict(cfg)
        trial[key] = v
        try:
            cfgmod.validate(trial)
        except cfgmod.ConfigError as e:
            print("  invalid: %s — nothing written" % e)
            continue
        cfg = trial
        cfgmod.save(cfg)
        cfg = cfgmod.load()  # validate what we wrote
        print("  %s = %s" % (key, json.dumps(cfg[key])))


def cmd_settings(args):
    cfg = cfgmod.load()
    if args.action == "show":
        lines = ["%s settings (%s)" % (PREFIX, cfgmod.config_path())]
        for k, v in sorted(cfg.items()):
            label = cfgmod.BEHAVIOUR_LABELS.get(k)
            lines.append("  %-20s %s%s" % (k, json.dumps(v), ("   # " + label) if label else ""))
        out(args, "\n".join(lines), cfg)
        return 0
    if args.action == "set":
        if not args.key or args.value is None:
            print("usage: lasting-plans settings set KEY VALUE", file=sys.stderr)
            return 2
        cfg[args.key] = cfgmod.parse_value(args.key, args.value)
    elif args.action == "reset":
        if not args.key or args.key not in cfgmod.DEFAULTS:
            print("usage: lasting-plans settings reset KEY", file=sys.stderr)
            return 2
        cfg[args.key] = cfgmod.DEFAULTS[args.key]
    cfgmod.save(cfg)
    cfgmod.load()  # validate what we wrote
    print("%s: %s = %s" % (PREFIX, args.key, json.dumps(cfg[args.key])))
    if args.key in ("scheduler_enabled", "interval_seconds", "source_dir", "archive_root") and scheduler.state().get("installed"):
        ok, msg = (scheduler.install(LIB_DIR) if cfg["scheduler_enabled"] else scheduler.uninstall())
        print("  watcher: %s" % msg)
    return 0


def cmd_scheduler(args):
    if args.action == "status":
        st = scheduler.state()
        out(args, "%s watcher: %s" % (PREFIX, json.dumps(st, indent=2)), st)
        return 0 if st.get("running") else 5
    if args.action == "install":
        ok, msg = scheduler.install(LIB_DIR)
    else:
        ok, msg = scheduler.uninstall()
    print("%s: %s" % (PREFIX, msg))
    if ok and args.action == "install":
        st = scheduler.state()
        print("  effective state: loaded=%s running=%s" % (st.get("loaded"), st.get("running")))
    return 0 if ok else 1


def cmd_watch(args):
    from . import watch
    watch.run(once=args.once, max_seconds=args.max_seconds)
    return 0


def cmd_setup(args):
    """Idempotent first run: create the archives, import, install the watcher (opt-out)."""
    print("%s setup — local only, no network, no account." % PREFIX)
    lib = engine.Library()
    for _t, how in engine.prepare_roots(lib).items():
        print("  archive %s: %s" % (lib.root, how))
    rc = cmd_sync(argparse.Namespace(json=False, verbose=False, no_push=False))
    cfg = cfgmod.load()
    if args.no_scheduler or not cfg["scheduler_enabled"]:
        print("  watcher: not installed (%s)" % ("--no-scheduler" if args.no_scheduler else "scheduler_enabled=false"))
    else:
        ok, msg = scheduler.install(LIB_DIR)
        print("  watcher: %s" % msg)
        print("  opt out any time: lasting-plans scheduler uninstall")
    return rc


def cmd_complete(args):
    """Mark a plan completed: sets **Status:** and moves it to _ARCHIVED/ now."""
    from . import sorting
    lib = engine.Library()
    if args.dry_run:
        d = _one(lib, args.ref)
        text = open(d.path, encoding="utf-8", errors="replace").read() if os.path.exists(d.path) else ""
        ok, reason = sorting.is_complete(lib, d, text, time.time())
        out(args, "%s: %s — would move to %s now (%s)" % (PREFIX, args.ref, lib.cfg.get("archive_subdir"), reason or "explicit"),
            {"ref": args.ref, "would_move": True})
        return 0
    try:
        new_rel = sorting.complete(lib, args.ref)
    except LookupError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 3
    out(args, "%s: %s completed — moved to %s" % (PREFIX, args.ref, new_rel),
        {"ref": args.ref, "new_relpath": new_rel})
    return 0


def cmd_probe(args):
    """Authoring-time probes: every backticked path/command exists; handed-over files committed."""
    from . import probe
    if not os.path.isfile(os.path.expanduser(args.plan)):
        print("%s: no such plan file %r" % (PREFIX, args.plan), file=sys.stderr)
        return 2
    if args.repo and not os.path.isdir(os.path.expanduser(args.repo)):
        print("%s: --repo %r is not a directory" % (PREFIX, args.repo), file=sys.stderr)
        return 2
    res = probe.probe(args.plan, args.repo)
    out(args, probe.render(res), res)
    return res["exit"]


def cmd_import(args):
    """Import a document from archive to source folder (reverse import)."""
    lib = engine.Library()
    result, sha = engine.import_to_source(lib, args.ref, force_type="playbook" if args.force_playbook else None)
    if "error" in result:
        print("%s: %s" % (PREFIX, result["error"]), file=sys.stderr)
        return 2
    if args.dry_run:
        if result.get("conflict"):
            print("%s: CONFLICT — source has diverged from last import" % PREFIX)
            print("  dest: %s" % result["dest_path"])
            print("  source hash: %s" % (result.get("source_sha256") or "n/a")[:16])
            print("  archive hash: %s" % (result.get("archive_sha256") or "n/a")[:16])
            print("  last common: %s" % (result.get("last_common_sha") or "n/a")[:16])
            print("  Use --force-playbook to override (if playbook) or resolve manually")
            return 5
        print("%s import preview:" % PREFIX)
        print("  doc: %s" % result.get("archive_relpath", args.ref))
        print("  dest: %s" % result["dest_path"])
        print("  source exists: %s" % result["source_exists"])
        if result.get("has_diverged"):
            print("  ⚠ source has diverged from last import")
        return 0
    print("%s: imported %s to %s" % (PREFIX, args.ref, result["dest_path"]))
    if sha:
        print("  commit: %s" % sha[:10])
    return 0


def cmd_waypoints(args):
    """Waypoints integration commands."""
    lib = engine.Library()
    if args.action == "status":
        wp_diag = waypoints.get_waypoints_diagnostics()
        lines = ["%s waypoints integration" % PREFIX]
        if wp_diag["live_available"]:
            lines.append("  live waypoints: %d (contract %d)" % (wp_diag["live_count"], wp_diag["live_contract"]))
            lines.append("  archive waypoints: %d (contract %s)" % (wp_diag["archive_count"], wp_diag["archive_contract"] or "n/a"))
            lines.append("  waypoints checkout: %s" % wp_diag["waypoints_path"])
        else:
            lines.append("  integration unavailable: %s" % (
                "waypoints core not found" if not wp_diag["core_module_available"] else "invalid contract"))
        out(args, "\n".join(lines), wp_diag)
        return 0 if wp_diag["live_available"] else 5

    if args.action == "links":
        live_wps = waypoints.load_live_waypoints()
        archive_wps = waypoints.load_archive_waypoints()
        if not live_wps and not archive_wps:
            print("%s: waypoints not available" % PREFIX, file=sys.stderr)
            return 5

        links_found = []
        for d in lib.docs:
            result = waypoints.get_linked_waypoints_for_doc(d, live_wps, archive_wps)
            if result["live"] or result["archive"]:
                links_found.append({
                    "doc_id": d.id,
                    "doc_path": d.sc["archive_relpath"],
                    "live": [{"id": w["id"], "title": w["title"][:80], "status": waypoints.get_waypoint_status(w)} for w in result["live"]],
                    "archive": [{"id": w["id"], "title": w["title"][:80], "status": waypoints.get_waypoint_status(w)} for w in result["archive"]],
                })

        if args.json:
            out(args, "", {"links": links_found})
        else:
            if not links_found:
                print("%s: no waypoint links found in archive" % PREFIX)
            else:
                for link in links_found:
                    print("%s  %s (%s)" % (PREFIX, link["doc_path"], link["doc_id"]))
                    for wp in link["live"]:
                        print("    %s  %s  [%s]" % (PREFIX, wp["id"], wp["title"]))
                    for wp in link["archive"]:
                        print("    %s  %s  [%s]" % (PREFIX, wp["id"], wp["title"]))
        return 0

    return 2


def cmd_migrate(args):
    """Migrate existing Git repo in source folder (read-only audit + import)."""
    lib = engine.Library()
    audit, imported = engine.migrate_existing_git_repo(lib, keep_existing=not args.apply)
    if args.apply:
        lines = ["%s migration applied:" % PREFIX]
        lines.append("  imported: %d files" % imported)
        for item in audit.get("imported", []):
            lines.append("    %s (%s)" % (item["path"], item["id"]))
        for item in audit.get("skipped", []):
            lines.append("    skipped: %s (%s)" % (item["path"], item["reason"]))
        out(args, "\n".join(lines), audit)
    else:
        lines = ["%s migration preview (dry-run):" % PREFIX]
        lines.append("  existing Git repo: %s" % ("yes" if audit.get("source_is_git_repo") else "no"))
        if audit.get("source_is_git_repo"):
            lines.append("  has remote: %s" % audit.get("has_remote"))
            lines.append("  files in source: %d" % len(audit.get("existing_files", [])))
            lines.append("  would import: %d" % sum(1 for f in audit.get("existing_files", []) if f not in [s["path"] for s in audit.get("skipped", [])]))
            lines.append("  would skip: %d" % len(audit.get("skipped", [])))
        out(args, "\n".join(lines), audit)
    return 0


def cmd_disaster_drill(args):
    """Run corruption and disaster recovery drill."""
    lib = engine.Library()
    results = engine.disaster_recovery_drill(lib)
    lines = ["%s disaster recovery drill:" % PREFIX]
    lines.append("  git checkout test: %s" % ("PASS" if results["git_checkout_test"] else "FAIL"))
    lines.append("  metadata restore test: %s" % ("PASS" if results["metadata_restore_test"] else "FAIL"))
    lines.append("  tags preserved test: %s" % ("PASS" if results["tags_preserved_test"] else "FAIL"))
    if results["errors"]:
        lines.append("  errors:")
        for err in results["errors"]:
            lines.append("    - %s" % err)
    out(args, "\n".join(lines), results)
    return 0 if all([results["git_checkout_test"], results["metadata_restore_test"]]) else 5


def cmd_privacy_audit(args):
    """Audit archives for potential secrets."""
    lib = engine.Library()
    suspicious = engine.privacy_secrets_audit(lib)
    lines = ["%s privacy/secrets audit:" % PREFIX]
    if not suspicious:
        lines.append("  no suspicious patterns found")
    else:
        lines.append("  %d file(s) with potential secrets:" % len(suspicious))
        for item in suspicious:
            lines.append("    %s (%s) — %s" % (item["id"], item["path"], item["pattern"]))
    out(args, "\n".join(lines), {"suspicious": suspicious})
    return 0 if not suspicious else 5


def cmd_search_save(args):
    """Save a named search for reuse."""
    cfg = cfgmod.load()
    searches = cfg.get("saved_searches", {})
    if args.name in searches:
        print("%s: search %r already exists; use different name or delete first" % (PREFIX, args.name), file=sys.stderr)
        return 2
    searches[args.name] = {
        "query": args.query,
        "regex": args.regex,
        "history": args.history,
        "type": args.type,
        "labels": args.label or [],
    }
    cfg["saved_searches"] = searches
    cfgmod.save(cfg)
    print("%s: saved search %r" % (PREFIX, args.name))
    return 0


def cmd_search_list(args):
    """List saved searches."""
    cfg = cfgmod.load()
    searches = cfg.get("saved_searches", {})
    if not searches:
        print("%s: no saved searches" % PREFIX)
        return 0
    lines = ["%s saved searches:" % PREFIX]
    for name, params in searches.items():
        q = params["query"]
        flags = []
        if params.get("regex"):
            flags.append("regex")
        if params.get("history"):
            flags.append("history")
        if params.get("type"):
            flags.append("type:%s" % params["type"])
        if params.get("labels"):
            flags.append("labels:%s" % ",".join(params["labels"]))
        lines.append("  %s: %s [%s]" % (name, q, ", ".join(flags) or "default"))
    out(args, "\n".join(lines), searches)
    return 0


def cmd_search_run(args):
    """Run a saved search by name."""
    cfg = cfgmod.load()
    searches = cfg.get("saved_searches", {})
    if args.name not in searches:
        print("%s: no saved search named %r" % (PREFIX, args.name), file=sys.stderr)
        return 3
    params = searches[args.name]
    lib = engine.Library()
    hits = engine.search(lib, params["query"], regex=params.get("regex", False),
                         limit=args.limit + args.offset)[args.offset:]
    if params.get("history"):
        hits = library.search_history(lib, params["query"], regex=params.get("regex", False),
                                      limit=args.limit + args.offset)[args.offset:]
    if params.get("type"):
        hits = [h for h in hits if h.get("type") == params["type"]]
    if params.get("labels"):
        lib_docs = {d.id: d for d in lib.docs}
        hits = [h for h in hits if h.get("id") in lib_docs and
                all(lbl in library.labels_of(lib_docs[h["id"]]) for lbl in params["labels"])]
    if not hits:
        out(args, "%s: no match for saved search %r" % (PREFIX, args.name), {"hits": []})
        return 3
    lines = []
    for h in hits:
        lines.append("%s  %s  (%d match%s%s)" % (h["id"], h["path"], h["matches"], "" if h["matches"] == 1 else "es",
                                                ", name" if h["name_match"] else ""))
        lines += ["    … %s …" % s for s in h["snippets"]]
    out(args, "\n".join(lines), {"hits": hits, "search_name": args.name})
    return 0


def cmd_search_rm(args):
    """Delete a saved search."""
    cfg = cfgmod.load()
    searches = cfg.get("saved_searches", {})
    if args.name not in searches:
        print("%s: no saved search named %r" % (PREFIX, args.name), file=sys.stderr)
        return 3
    del searches[args.name]
    cfg["saved_searches"] = searches
    cfgmod.save(cfg)
    print("%s: deleted saved search %r" % (PREFIX, args.name))
    return 0


def cmd_duplicates(args):
    """Find exact or near-duplicate documents in archives."""
    lib = engine.Library()
    if args.exact_only:
        # Only exact duplicates
        results = engine.find_duplicates(lib, threshold=1.0, min_length=args.min_length)
        results["near"] = []
    else:
        results = engine.find_duplicates(lib, threshold=args.threshold, min_length=args.min_length)

    lines = ["%s duplicate scan:" % PREFIX]
    if not results["exact"] and not results["near"]:
        lines.append("  no duplicates found")
    else:
        if results["exact"]:
            lines.append("  EXACT duplicates (%d groups):" % len(results["exact"]))
            for g in results["exact"]:
                lines.append("    SHA: %s" % g["sha256"][:16])
                for d in g["docs"]:
                    lines.append("      %s  %s" % (d["id"], d["path"]))
        if results["near"]:
            lines.append("  NEAR duplicates (%d pairs, threshold >= %.0f%%):" % (len(results["near"]), args.threshold * 100))
            for g in results["near"][:20]:
                lines.append("    %.1f%% similar:" % (g["similarity"] * 100))
                for d in g["docs"]:
                    lines.append("      %s  %s" % (d["doc"].id, d["doc"].sc["archive_relpath"]))
            if len(results["near"]) > 20:
                lines.append("    ... %d more (use --exact-only or raise threshold)" % (len(results["near"]) - 20))

    out(args, "\n".join(lines), results)
    return 0


def cmd_backup(args):
    """Backup archive(s) to a local destination folder (external drive, etc.)."""
    lib = engine.Library()
    kind = args.kind if args.kind in ("plan", "playbook") else None
    success, failed = engine.backup_to_destination(lib, args.destination, kind)
    lines = ["%s backup to %s:" % (PREFIX, args.destination)]
    lines.append("  copied: %d file(s)" % success)
    if failed:
        lines.append("  failed: %d" % len(failed))
        for f in failed[:10]:
            lines.append("    %s: %s" % (f.get("id", "unknown"), f.get("error", f.get("path", "unknown"))))
    out(args, "\n".join(lines), {"success": success, "failed": failed})
    return 0 if not failed else 5


# ------------------------------------------------------------------ menu

MENU = [
    ("status", "Status dashboard", []),
    ("sync", "Sync now (import new/changed plans)", []),
    ("list", "List documents", []),
    ("search", "Search full text", ["query"]),
    ("search --history", "Search every past revision", ["query"]),
    ("list --group-by month", "Documents by creation month", []),
    ("show", "Show a document", ["ref"]),
    ("history", "History of a document", ["ref"]),
    ("diff", "Diff latest change of a document", ["ref"]),
    ("doctor", "Doctor (health checks)", []),
    ("repair", "Repair now (what the background does)", []),
    ("repair --dry-run", "Preview repairs and sort moves", []),
    ("complete", "Mark a plan completed (moves it to _ARCHIVED)", ["ref"]),
    ("probe", "Probe a plan's paths/commands before handoff", ["plan"]),
    ("behaviour", "Behaviour settings (opt-outs)", []),
    ("remote status", "Remote backup status", []),
    ("settings show", "Show settings", []),
    ("scheduler status", "Watcher status", []),
    ("waypoints status", "Waypoints integration status", []),
    ("waypoints links", "List all waypoint links in archive", []),
    ("search-list", "List saved searches", []),
    ("search-run", "Run a saved search", ["name"]),
    ("search-save", "Save a search", ["name", "query"]),
    ("search-rm", "Delete a saved search", ["name"]),
]


def menu(parser):
    cmd_status(argparse.Namespace(json=False))
    while True:
        print()
        for i, (_, label, _) in enumerate(MENU, 1):
            print("  %2d) %s" % (i, label))
        print("   q) quit")
        try:
            c = input("%s > " % PREFIX).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if c.lower() in ("q", "quit", ""):
            return 0
        if not c.isdigit() or not 1 <= int(c) <= len(MENU):
            print("pick 1-%d or q" % len(MENU))
            continue
        verb, _, params = MENU[int(c) - 1]
        argv = verb.split()
        try:
            for p in params:
                argv.append(input("  %s: " % p).strip())
        except (EOFError, KeyboardInterrupt):
            print()
            continue
        print("  $ lasting-plans %s" % " ".join(shlex.quote(a) for a in argv))
        try:
            dispatch(parser, argv)
        except SystemExit:
            pass


# ------------------------------------------------------------------ parser

def build_parser():
    p = argparse.ArgumentParser(
        prog="lasting-plans",
        description="📜 Lasting Plans — keep Claude Code plans and playbooks in one visible, Git-versioned archive "
                    "(~/Claude-plans, mirroring the plans folder layout) that the 30-day plans sweep cannot touch. "
                    "Bare `lasting-plans` on a terminal opens a menu; otherwise prints status.",
        epilog=ENV_HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version="lasting-plans " + __version__)
    sub = p.add_subparsers(dest="cmd")

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_, description=help_)
        s.add_argument("--json", action="store_true", help="machine-readable output")
        s.set_defaults(fn=fn)
        return s

    add("status", cmd_status, "dashboard: what is protected, what is not, watcher state")
    s = add("sync", cmd_sync, "scan the source and archives once and commit changes (and auto-push, if on)")
    s.add_argument("-v", "--verbose", action="store_true")
    s.add_argument("--no-push", action="store_true", help="skip the remote push this time")
    s = add("list", cmd_list, "list archived documents")
    s.add_argument("--type", choices=["plan", "playbook"])
    s.add_argument("--label", action="append", help="only documents with this label (repeatable = all of them)")
    s.add_argument("--group-by", choices=["month", "year", "day"], help="group by CREATION date; `unknown` last")
    s.add_argument("--limit", type=int, default=50, help="0 = no limit (per group with --group-by)")
    s.add_argument("--offset", type=int, default=0)
    s = add("show", cmd_show, "show one document's metadata and text")
    s.add_argument("ref", help="id, id prefix, or path fragment")
    s.add_argument("--full", action="store_true", help="whole text (default: first --lines)")
    s.add_argument("--rev", help="show an older revision: N, -N, first, latest, @YYYY-MM-DD, or a sha")
    s.add_argument("--lines", type=int, default=40)
    s = add("search", cmd_search, "search the FULL text of every archived document")
    s.add_argument("query")
    s.add_argument("--regex", action="store_true")
    s.add_argument("--history", action="store_true", help="search EVERY committed revision, including deleted text")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--offset", type=int, default=0)
    s.add_argument("--save-as", help="save this search with a name for later reuse")
    s = add("history", cmd_history, "commits touching a document (content vs metadata)")
    s.add_argument("ref")
    s = add("diff", cmd_diff, "diff a document: latest content change, or REV_A [REV_B] "
            "(N, -N, first, latest, @YYYY-MM-DD, or a sha)")
    s.add_argument("ref")
    s.add_argument("rev_a", nargs="?")
    s.add_argument("rev_b", nargs="?")
    s = add("meta", cmd_meta, "record dates/tags in the sidecar and apply them to the archive file")
    s.add_argument("ref")
    s.add_argument("--created", help="ISO date/time (local if no zone)")
    s.add_argument("--modified")
    s.add_argument("--tag", action="append", help="Finder tag to ADD (repeatable; never removes)")
    s.add_argument("--apply", action="store_true", help="re-apply recorded metadata (e.g. after a clone)")
    s = add("reclassify", cmd_reclassify, "change a document's plan/playbook label — the file stays put "
            "(no REF: list documents the classifier would now file differently)")
    s.add_argument("ref", nargs="?")
    s.add_argument("type", nargs="?", choices=["plan", "playbook"])
    s = add("recover-dates", cmd_recover_dates,
            "after a DOCUMENTED loss of file dates, recover them from backup mtimes and the dates "
            "written in each document (dry run unless --apply)")
    s.add_argument("--since", required=True, help="start of the loss window: documents whose recorded creation date is in it (or unknown)")
    s.add_argument("--until", help="end of the window (default: --since + 1 day)")
    s.add_argument("--mtimes", help="recovery TSV: verdict, path, current_mtime, backup_mtime (only 'exact' rows used)")
    s.add_argument("--apply", action="store_true", help="write the dates (default: show what would change)")
    s.add_argument("--reason", help="what lost the dates; recorded in each sidecar (required with --apply)")
    s.add_argument("-v", "--verbose", action="store_true")
    s = add("label", cmd_label, "explicit topic labels: `label` lists them, `label REF --add X --remove Y` edits")
    s.add_argument("ref", nargs="?")
    s.add_argument("--add", action="append")
    s.add_argument("--remove", action="append")
    s = add("remote", cmd_remote, "optional PRIVATE off-machine copy of the archive: status [--verify] | set | create-github | push | off | clone")
    s.add_argument("action", choices=["status", "set", "create-github", "push", "off", "clone"])
    s.add_argument("archive", nargs="?", help="URL (set/clone) or OWNER/NAME (create-github); legacy plan|playbook kind accepted and ignored")
    s.add_argument("url", nargs="?", help="Git URL (set/clone) or OWNER/NAME (create-github)")
    s.add_argument("--verify", action="store_true", help="status: read the remote's tip now (network)")
    s.add_argument("--confirm-private", action="store_true", help="accept a non-GitHub URL whose privacy cannot be checked")
    s = add("complete", cmd_complete, "mark a plan completed (sets **Status:** and moves it to _ARCHIVED/ now)")
    s.add_argument("ref", help="document id, prefix, or path")
    s.add_argument("--dry-run", action="store_true", help="show what would happen")
    s = add("probe", cmd_probe, "before handoff: check every backticked path/command in a plan exists and its handed-over files are committed (exit 1 on any gap)")
    s.add_argument("plan", help="path to the plan file")
    s.add_argument("--repo", help="the code repo the plan targets (default: the plan's git toplevel)")
    s = add("import", cmd_import, "opt-in copy from archive to source folder (reverse import)")
    s.add_argument("ref", help="document id, prefix, or path fragment")
    s.add_argument("--force-playbook", action="store_true", help="allow importing playbooks (default: plans only)")
    s.add_argument("--dry-run", action="store_true", help="preview only, do not copy")
    s = add("migrate", cmd_migrate, "migrate existing Git repo in source folder (read-only audit + import)")
    s.add_argument("--apply", action="store_true", help="actually import missing files (default: dry-run)")
    s = add("disaster-drill", cmd_disaster_drill, "run corruption and disaster recovery drill")
    s = add("privacy-audit", cmd_privacy_audit, "audit archives for potential secrets")
    s = add("search-save", cmd_search_save, "save a named search for reuse")
    s.add_argument("name")
    s.add_argument("--query", required=True)
    s.add_argument("--regex", action="store_true")
    s.add_argument("--history", action="store_true")
    s.add_argument("--type", choices=["plan", "playbook"])
    s.add_argument("--label", action="append")
    s = add("search-list", cmd_search_list, "list saved searches")
    s = add("search-run", cmd_search_run, "run a saved search by name")
    s.add_argument("name")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--offset", type=int, default=0)
    s = add("search-rm", cmd_search_rm, "delete a saved search")
    s.add_argument("name")
    s = add("duplicates", cmd_duplicates, "find exact or near-duplicate documents in archives")
    s.add_argument("--threshold", type=float, default=0.9, help="similarity threshold for near-duplicates (0.0-1.0)")
    s.add_argument("--min-length", type=int, default=100, help="minimum document length to consider")
    s.add_argument("--exact-only", action="store_true", help="only show exact SHA256 duplicates")
    s = add("backup", cmd_backup, "backup archive(s) to a local destination folder (external drive, etc.)")
    s.add_argument("destination", help="path to backup destination folder")
    s.add_argument("--kind", choices=["plan", "playbook"], help="backup only this archive (default: both)")
    add("doctor", cmd_doctor, "health checks, including last scan's pending items and the auto-repair section")
    s = add("repair", cmd_repair, "run one background repair pass now (what the watcher/hook do automatically)")
    s.add_argument("--dry-run", action="store_true", help="list what would be fixed, write nothing")
    s = add("behaviour", cmd_behaviour, "behaviour settings (the opt-outs): interactive on a TTY, prints the table otherwise")
    s = add("settings", cmd_settings, "show / set / reset settings")
    s.add_argument("action", choices=["show", "set", "reset"])
    s.add_argument("key", nargs="?")
    s.add_argument("value", nargs="?")
    s = add("scheduler", cmd_scheduler, "install / uninstall / status of the launchd watcher")
    s.add_argument("action", choices=["install", "uninstall", "status"])
    s = add("watch", cmd_watch, "run the watch-folder loop in the foreground (what launchd runs)")
    s.add_argument("--once", action="store_true")
    s.add_argument("--max-seconds", type=float, help=argparse.SUPPRESS)
    s = add("setup", cmd_setup, "first run: create archives, import, install the watcher")
    s.add_argument("--no-scheduler", action="store_true")
    s = add("waypoints", None, "waypoints integration: status | links")
    s.add_argument("action", choices=["status", "links"])
    s.set_defaults(fn=cmd_waypoints)
    return p


def dispatch(parser, argv):
    args = parser.parse_args(argv)
    if not getattr(args, "fn", None):
        if sys.stdin.isatty() and sys.stdout.isatty():
            return menu(parser)
        return cmd_status(argparse.Namespace(json=False))
    try:
        return args.fn(args)
    except cfgmod.ConfigError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 2
    except gitrepo.GitError as e:
        print("%s: %s" % (PREFIX, e), file=sys.stderr)
        return 1


def main(argv=None):
    parser = build_parser()
    rc = dispatch(parser, sys.argv[1:] if argv is None else argv)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())
