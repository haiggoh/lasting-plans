"""`lasting-plans probe <plan>` — authoring-time existence probes for a plan (2.7.0).

Every backticked path or command a plan names must exist, and the files it hands over must be
committed: a worktree cut from HEAD does not carry untracked or dirty files. Measured
2026-12-14: two free models wrote and cross-reviewed a plan that named a nonexistent `rtc-ship`
CLI and lived untracked in the repo its executor would branch from.

shortcut: inline backticks only (fenced blocks are not probed); a single bare word is treated as
an identifier, not a command or path (a lone `rtc-ship` is not PATH-checked — QC M1 dissent,
2026-12-14); lone directories and absolute non-repo routes (e.g. `/api/v1/x`) are still probed
as paths — add a `probe-ignore:` line when a plan needs them skipped.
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
FAILING = ("MISSING", "UNTRACKED", "DIRTY", "IGNORED", "NOGIT")
SEG_RE = re.compile(r"&&|\|\||\||;")
CLAUSE_RE = re.compile(r"[.:;!?]")  # a negation binds only within its own clause
BUILTINS = frozenset("source export type eval exec cd umask alias unalias set unset read shift "
                     "return trap wait jobs fg bg pushd popd dirs let hash ulimit command "
                     "builtin caller declare local mapfile readarray shopt suspend disown "
                     "enable help history logout".split())


def _toplevel(path):
    d = path if os.path.isdir(path) else os.path.dirname(path)
    r = subprocess.run(["git", "-C", d or ".", "rev-parse", "--show-toplevel"],
                       capture_output=True, text=True, errors="replace")
    return r.stdout.strip() if r.returncode == 0 else None


def _git_state(path, repo_top):
    """None (clean or outside repo_top), or UNTRACKED/DIRTY/IGNORED for a path inside repo_top."""
    if not repo_top or not os.path.exists(path):
        return None
    real, top = os.path.realpath(path), os.path.realpath(repo_top)
    if not real.startswith(top + os.sep):
        return None
    r = subprocess.run(["git", "-C", top, "status", "--porcelain", "--ignored", "--", real],
                       capture_output=True, text=True, errors="replace")
    code = r.stdout[:2]
    if not code.strip():
        return None
    if code == "!!":
        return "IGNORED"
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
    # Letter-initial extension only: `v1.0` / `release/v2.0` are versions/refs, not files.
    # The cap (15) covers real dotfiles (.gitignore, .editorconfig) without matching versions.
    return bool(re.search(r"\.[A-Za-z][A-Za-z0-9]{0,15}$", LINE_SUFFIX_RE.sub("", word).rstrip("/")))


def _is_filepath(word):
    """A lone token that names a file system location — not `/slash-cmd` or `a.b/c/d` prose."""
    if not _is_pathish(word) or (word.startswith("/") and word.count("/") == 1):
        return False
    return word.startswith(("~", "/", "./", "../")) or word.endswith("/") or _has_ext(word)


def _is_fileword(word):
    """A bare filename with a letter-initial extension (`spec.md`, `script.py`) — no slash."""
    if "/" in word or word.startswith(("~", "./", "../")) or any(c in word for c in PLACEHOLDER):
        return False
    return _has_ext(word)


def _args_of(words, ignore):
    """File-shaped arguments: plain flags excluded, `k=value` tails and ignored entries in."""
    out = []
    for w in words[1:]:
        tail = w.split("=", 1)[1] if "=" in w else w
        if (w.startswith("-") and "=" not in w) or w in ignore or tail in ignore:
            continue
        if _is_fileword(tail) or (_is_pathish(tail) and _has_ext(tail)):
            out.append(tail)
    return out


def _check_names(words, ignore, add, n):
    """`command -v <name>` / `type -a <name>`: the named command must be on PATH."""
    name_flags = {"-v", "-V", "-a", "--all", "-p", "--path", "--describe", "-t"}
    if not any(w in name_flags for w in words[1:]):
        return
    for w in words[1:]:
        if w.startswith("-") or w in ignore:
            continue
        if CLI_WORD_RE.match(w) and not shutil.which(w):
            add(w, n, "MISSING", "command %r is not on PATH - probe it (`command -v`) "
                "or name the real script by path" % w)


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
            add(tok, n, "MISSING", "no such path (resolved %s) - qualify it with its owning repo, "
                "or state its absence in prose" % p)
            return
        st = _git_state(p, repo_top)
        if st == "IGNORED":
            add(tok, n, st, "ignored by git - a worktree cut from HEAD will not contain it; "
                "name it on a probe-ignore: line if the absence is deliberate")
        elif st:
            add(tok, n, st, "%s in git - a worktree cut from HEAD will not contain this version; "
                "commit it before handoff" % st.lower())
        else:
            add(tok, n, "OK", p)

    for n, ln in enumerate(lines, 1):
        prev = 0
        for m in TOKEN_RE.finditer(ln):
            tok = m.group(1)
            # A negation binds to the token it precedes, not to the whole line: "There is
            # no `a`" is a stated absence, but "use `b` instead" is a replacement claim.
            prefix, prev = ln[prev:m.start()], m.end()
            if (CREATE_RE.match(ln) or IGNORE_RE.match(ln)
                    or NEGATION_RE.search(CLAUSE_RE.split(prefix)[-1])):
                continue
            # Quoted text is a VALUE (a title, a config string), never a path or command:
            # blank it instead of skipping the token, or `tool <x> "<title>"` goes unprobed
            # (2.7.0 regression). `KEY="v"` / `f(...) == "v"` still drop out on their first word.
            tok = re.sub(r"\"[^\"]*\"|'[^']*'", "_", tok)
            for seg in SEG_RE.split(tok):
                # a redirect target is created, not claimed - but never split "<placeholder>"
                seg = re.split(r"\s>>?\s*", seg.strip(), maxsplit=1)[0]
                if not seg.strip():
                    continue
                words = seg.split()
                if not words or words[0].startswith("-"):
                    continue
                first = words[0]
                if first in ignore:
                    continue
                if len(words) > 1 and words[1] in ("=", "==", "!=", ":=", "+=", "->", "=>"):
                    continue  # `user.name = "x"`, `a == b`: an expression, not a command
                args = _args_of(words, ignore)
                if len(words) == 1:
                    if _is_filepath(first) or _is_fileword(first):
                        check_path(seg, first, n)
                    continue
                if _is_pathish(first):
                    check_path(first, first, n)
                    for w in args:
                        check_path(w, w, n)
                elif CLI_WORD_RE.match(first):
                    if first in BUILTINS:
                        add(seg, n, "OK", "shell builtin")
                        if first in ("command", "type"):
                            _check_names(words, ignore, add, n)
                        else:
                            # cd/source/export targets must exist even when not file-shaped.
                            for w in words[1:]:
                                tail = w.split("=", 1)[1] if "=" in w else w
                                if (w.startswith("-") and "=" not in w) or w in ignore or tail in ignore:
                                    continue
                                if _is_pathish(tail) or _is_fileword(tail):
                                    check_path(tail, tail, n)
                    elif not shutil.which(first):
                        add(seg, n, "MISSING", "command %r is not on PATH - probe it "
                            "(`command -v`) or name the real script by path" % first)
                        continue
                    elif not args:
                        add(seg, n, "OK", shutil.which(first))
                    for w in args:
                        check_path(w, w, n)
    # The plan itself travels with the work: untracked or dirty means a worktree cut from
    # HEAD will not contain this version.
    st = _git_state(plan, repo_top)
    if st:
        add(plan, 0, st, "the plan itself is %s - a worktree cut from HEAD will not contain "
            "this version (pass --repo if the plan does not ship with this repo)" % st.lower())
    if repo_top is None:
        add(plan, 0, "NOGIT", "the plan is outside any git repository - the git state of the "
            "files it hands over cannot be verified; pass --repo <path>")
    empty = not findings
    failed = [f for f in findings if f["status"] in FAILING]
    return {"plan": plan, "repo": repo, "findings": findings, "empty": empty,
            "failed": len(failed), "exit": 1 if (failed or empty) else 0}


def render(res):
    out = ["probe: %s (repo %s)" % (res["plan"], res["repo"])]
    for f in res["findings"]:
        if f["status"] != "OK":
            out.append("  %-9s line %-4s `%s` - %s" % (f["status"], f["line"], f["token"], f["detail"]))
    ok = sum(1 for f in res["findings"] if f["status"] == "OK")
    if res["empty"]:
        out.append("  FAIL: zero probeable paths or commands — an empty extraction proves nothing")
    else:
        out.append("  %d ok, %d failing" % (ok, res["failed"]))
    return "\n".join(out)
