#!/usr/bin/env python3
"""PreToolUse hook: before git fetch / push / branch creation / any
`git worktree add` (Bash), EnterWorktree, or a worktree-isolated Agent, fetch
origin and fast-forward local staging / master / main to origin like a pull
would. Diverged branches and failed fast-forwards are left as is with a
warning. Never blocks: always exit 0; warnings go to stdout as JSON
(systemMessage + additionalContext).

ponytail: regex + shlex parsing of the command line; compound commands only
update the repo of the first matching git call. Only literal `cd <dir>`
segments are followed for the repo dir; env vars, pushd and subshells are not.
"""
import json, os, re, shlex, subprocess, sys

MAINLINES = ["origin/staging", "origin/master", "origin/main"]
WARN = []


def git(d, *args):
    r = subprocess.run(["git", "-C", d, *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def parse(cmd):
    """Return the repo dir (relative to cwd) of the first matching git call, or None."""
    cd = None
    for seg in re.split(r"&&|\|\||;|\|", cmd):
        try:
            t = shlex.split(seg)
        except ValueError:
            continue
        if t[:1] == ["cd"] and len(t) > 1:
            cd = os.path.join(cd or "", os.path.expanduser(t[1]))
            continue
        if not t or t[0] != "git":
            continue
        t, d = t[1:], None
        while t and t[0].startswith("-"):
            if t[0] == "-C" and len(t) > 1:
                d, t = t[1], t[2:]
            elif t[0] in ("-c",) and len(t) > 1:
                t = t[2:]
            else:
                t = t[1:]
        d = os.path.normpath(os.path.join(cd or "", d or ""))
        if not t:
            continue
        sub, rest = t[0], t[1:]
        pos = [a for a in rest if not a.startswith("-")]
        if (
            sub in ("fetch", "push")
            or sub == "worktree" and rest[:1] == ["add"]
            or sub in ("checkout", "switch") and any(f in rest for f in ("-b", "-B", "-c", "-C"))
            or sub == "branch" and pos and not any(
                f in rest for f in ("-d", "-D", "-m", "-M", "--delete", "--move", "--unset-upstream",
                                    "--set-upstream-to", "-u", "--list", "-l", "--show-current",
                                    "--contains", "--merged", "--no-merged", "-r", "-a", "-v", "-vv"))
        ):
            return d
    return None


def sync_mainlines(d):
    checked, path = {}, None
    for line in git(d, "worktree", "list", "--porcelain")[1].splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.startswith("branch refs/heads/"):
            checked[line[len("branch refs/heads/"):]] = path
    for m in MAINLINES:
        b = m.split("/", 1)[1]
        rc, remote = git(d, "rev-parse", "--verify", "-q", m)
        if rc != 0:
            continue
        rc, local = git(d, "rev-parse", "--verify", "-q", f"refs/heads/{b}")
        if rc != 0 or local == remote:
            continue
        if git(d, "merge-base", "--is-ancestor", local, remote)[0] != 0:
            if git(d, "merge-base", "--is-ancestor", remote, local)[0] != 0:
                WARN.append(f"check-base-fresh: local {b} has diverged from {m}, left as is")
            continue
        if b in checked:
            r = subprocess.run(["git", "-C", checked[b], "merge", "--ff-only", "-q", m], capture_output=True, text=True)
            if r.returncode != 0:
                WARN.append(f"check-base-fresh: could not fast-forward {b} in {checked[b]}: {r.stderr.strip()}")
        else:
            git(d, "update-ref", f"refs/heads/{b}", remote, local)


def main():
    data = json.load(sys.stdin)
    tool, ti = data.get("tool_name", "Bash"), data.get("tool_input", {})
    if tool == "Bash":
        d = parse(ti.get("command", ""))
    elif tool == "EnterWorktree" or ti.get("isolation") == "worktree":
        d = "."
    else:
        d = None
    if d is None:
        return
    d = os.path.join(data.get("cwd") or ".", d)
    if git(d, "rev-parse", "--git-dir")[0] != 0:
        return
    rc = subprocess.run(["git", "-C", d, "fetch", "-q", "origin"], capture_output=True, text=True, timeout=60)
    if rc.returncode != 0:
        WARN.append(f"check-base-fresh: git fetch failed, local staging/master not updated: {rc.stderr.strip()}")
        return
    sync_mainlines(d)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the tool call because of the hook itself
        WARN.append(f"check-base-fresh: skipped ({e})")
    if WARN:
        msg = "; ".join(WARN)
        print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {
            "hookEventName": "PreToolUse", "additionalContext": msg}}))
