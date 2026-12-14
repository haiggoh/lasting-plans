"""`lasting-plans probe <plan>` — authoring-time existence probes for a plan (2.7.0).

Every backticked path or command a plan names must exist, and the files it hands over must be
committed: a worktree cut from HEAD does not carry untracked or dirty files. Measured
2026-12-14: two free models wrote and cross-reviewed a plan that named a nonexistent `rtc-ship`
CLI and lived untracked in the repo its executor would branch from.

shortcut: inline backticks only (fenced blocks are not probed); prose words that look like a
CLI name need a `probe-ignore:` line — upgrade if false positives dominate in practice.
"""
import os
import re
import shutil
import subprocess

TOKEN_RE = re.compile(r"`([^`\n]+)`")
NEGATION_RE = re.compile(r"\b(no|not|never|don'?t|without|nonexistent|missing|isn'?t|doesn'?t)\b",
                         re.IGNORECASE)
CREATE_RE = re.compile(r"^\s*(?:[-*]\s*)?Create:", re.IGNORECASE)
IGNORE_RE = re.compile(r"^\s*probe-ignore:\s*(.+)$", re.IGNORECASE)
CLI_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._+-]*$")
LINE_SUFFIX_RE = re.compile(r":\d+(?:-\d+)?$")
PLACEHOLDER = ("<", ">", "*", "$", "{", "}", "…", "...", "?")
FAILING = ("MISSING", "UNTRACKED", "DIRTY")


def _toplevel(path):
    d = path if os.path.isdir(path) else os.path.dirname(path)
    r = subprocess.run(["git", "-C", d or ".", "rev-parse", "--show-toplevel"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _git_state(path, repo_top):
    """None (clean or outside repo_top), 'UNTRACKED' or 'DIRTY' for a FILE inside repo_top."""
    if not repo_top or not os.path.isfile(path):
        return None
    real, top = os.path.realpath(path), os.path.realpath(repo_top)
    if not real.startswith(top + os.sep):
        return None
    r = subprocess.run(["git", "-C", top, "status", "--porcelain", "--", real],
                       capture_output=True, text=True)
    code = r.stdout[:2]
    if not code.strip():
        return None
    return "UNTRACKED" if code == "??" else "DIRTY"


def _resolve(tok, repo, plan_dir):
    p = os.path.expanduser(LINE_SUFFIX_RE.sub("", tok))
    if os.path.isabs(p):
        return p
    for base in (repo, plan_dir):
        cand = os.path.normpath(os.path.join(base, p))
        if os.path.exists(cand):
            return cand
    return os.path.normpath(os.path.join(repo, p))


def _is_pathish(word):
    return ("/" in word or word.startswith("~")) and not any(c in word for c in PLACEHOLDER)


def _has_ext(word):
    return bool(re.search(r"\.[A-Za-z0-9]{1,8}$", LINE_SUFFIX_RE.sub("", word).rstrip("/")))


def _is_filepath(word):
    """A lone token that names a file system location — not `/slash-cmd` or `a.b/c/d` prose."""
    if not _is_pathish(word) or (word.startswith("/") and word.count("/") == 1):
        return False
    return word.startswith(("~", "/", "./", "../")) or word.endswith("/") or _has_ext(word)


def probe(plan, repo=None):
    plan = os.path.abspath(os.path.expanduser(plan))
    plan_dir = os.path.dirname(plan)
    repo = os.path.abspath(os.path.expanduser(repo)) if repo else (_toplevel(plan) or plan_dir)
    repo_top = _toplevel(repo)
    lines = open(plan, encoding="utf-8", errors="replace").read().splitlines()
    ignore = set()
    for ln in lines:
        m = IGNORE_RE.match(ln)
        if m:
            ignore.update(m.group(1).replace(",", " ").split())
    findings = []

    def add(tok, n, status, detail):
        findings.append({"token": tok, "line": n, "status": status, "detail": detail})

    def check_path(tok, word, n):
        p = _resolve(word, repo, plan_dir)
        if not os.path.exists(p):
            add(tok, n, "MISSING", "no such path (resolved %s) — qualify it with its owning repo, "
                "or state its absence in prose" % p)
            return
        st = _git_state(p, repo_top)
        if st:
            add(tok, n, st, "%s in git — a worktree cut from HEAD will not contain this version; "
                "commit it before handoff" % st.lower())
        else:
            add(tok, n, "OK", p)

    for n, ln in enumerate(lines, 1):
        if NEGATION_RE.search(ln) or CREATE_RE.match(ln) or IGNORE_RE.match(ln):
            continue
        for tok in TOKEN_RE.findall(ln):
            words = tok.strip().split()
            if not words or words[0].startswith("-"):
                continue
            first = words[0]
            if first in ignore:
                continue
            if len(words) == 1:
                if _is_filepath(first):
                    check_path(tok, first, n)
                continue
            if _is_pathish(first):
                check_path(tok, first, n)
            elif CLI_WORD_RE.match(first):
                if not shutil.which(first):
                    add(tok, n, "MISSING", "command %r is not on PATH — probe it "
                        "(`command -v`) or name the real script by path" % first)
                    continue
                # Only file-shaped args: a bare dir arg is often a destination the command creates.
                args = [w for w in words[1:] if _is_pathish(w) and _has_ext(w) and not w.startswith("-")]
                if not args:
                    add(tok, n, "OK", shutil.which(first))
                for w in args:
                    check_path(tok, w, n)
    # The plan itself travels with the work: untracked = absent from the executor's worktree.
    st = _git_state(plan, repo_top)
    if st == "UNTRACKED":
        add(plan, 0, st, "the plan itself is untracked — a worktree cut from HEAD will not "
            "contain it (pass --repo if the plan does not ship with this repo)")
    empty = not findings
    failed = [f for f in findings if f["status"] in FAILING]
    return {"plan": plan, "repo": repo, "findings": findings, "empty": empty,
            "failed": len(failed), "exit": 1 if (failed or empty) else 0}


def render(res):
    out = ["probe: %s (repo %s)" % (res["plan"], res["repo"])]
    for f in res["findings"]:
        if f["status"] != "OK":
            out.append("  %-9s line %-4s `%s` — %s" % (f["status"], f["line"], f["token"], f["detail"]))
    ok = sum(1 for f in res["findings"] if f["status"] == "OK")
    if res["empty"]:
        out.append("  FAIL: zero probeable paths or commands — an empty extraction proves nothing")
    else:
        out.append("  %d ok, %d failing" % (ok, res["failed"]))
    return "\n".join(out)
