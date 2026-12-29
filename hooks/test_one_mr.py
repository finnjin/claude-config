"""跑法：python3 -I ~/.claude/hooks/test_one_mr.py（用假的 glab、暫存 HOME，不連 GitLab）"""
import json, os, stat, subprocess, sys, tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "one-mr.py")
T = tempfile.TemporaryDirectory()
HOME = T.name
BIN, DB, WT, GW = (os.path.join(HOME, x) for x in ("bin", "db", "db-wt", "gw"))
os.mkdir(BIN)


def git(*a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True)


for d, name in ((DB, "group/app-one"), (GW, "group/app-two")):
    git("init", "-q", d)
    git("-C", d, "remote", "add", "origin", "git@gitlab.example:%s.git" % name)
    git("-C", d, "commit", "-q", "--allow-empty", "-m", "[AB-10] from commit")
git("-C", DB, "worktree", "add", "-q", WT, "-b", "wt")
with open(os.path.join(BIN, "glab"), "w") as f:
    f.write('#!/bin/sh\ncase "$2" in *app-one*) cat "$HOME/open.json";; *) echo "[]";; esac\n')
os.chmod(f.name, stat.S_IRWXU)


def opened(*mrs):
    with open(os.path.join(HOME, "open.json"), "w") as f:
        f.write("GitLab is down" if mrs == (None,) else json.dumps(
            [{"iid": i, "title": t, "source_branch": "b%d" % i} for i, t in mrs]))


def hook(event, cmd, session="s1", cwd=DB, response=None):
    r = subprocess.run([sys.executable, "-I", HOOK], text=True, capture_output=True, input=json.dumps({
        "hook_event_name": event, "session_id": session, "cwd": cwd, "tool_name": "Bash",
        "tool_input": {"command": cmd}, "tool_response": response}),
        env={"HOME": HOME, "PATH": BIN + ":" + os.environ["PATH"]})
    assert r.returncode == 0, r.stderr
    if not r.stdout:
        return "allow"
    why = json.loads(r.stdout)["hookSpecificOutput"]
    assert why["permissionDecision"] == "deny"
    why = why["permissionDecisionReason"]
    return "block" if "每次都會被擋" in why else "hint: other ticket" if "不要混進同一個 MR" in why else "hint: no ticket"


def pre(cmd, **k):
    return hook("PreToolUse", cmd, **k)


def created(iid, repo="group/app-one", session="s1"):
    hook("PostToolUse", 'glab mr create --title "x" --yes', session=session,
         response={"stdout": "https://gitlab.example/%s/-/merge_requests/%d\n" % (repo, iid)})


n = 0


def check(name, got, want):
    global n
    n += 1
    assert got == want, "%s: got %s, want %s" % (name, got, want)


def mr(title):
    return 'glab mr create --title "%s" --yes' % title


OPEN = (12, "[AB-10] Drop the XY-20 leftovers")
opened()
check("第一個 MR", pre(mr("[AB-10] Drop")), "allow")
created(12)
opened(OPEN)

# 真實踩過的指令：另一個 worktree、變數目錄、heredoc 說明、沒有 ticket
REAL = ('S=%s; cd $S/db-wt && git commit -q -F - <<\'EOF\'\ndocs: x\nEOF\ngit push -q; glab mr create --source-branch b '
        '--title "Decide before writing a script" --description "$(cat <<\'EOF\'\n- [AB-10] x\nEOF\n)" --yes 2>&1 | tail -1' % HOME)
check("另開的 MR，第一次", pre(REAL, cwd=GW), "hint: no ticket")
check("另開的 MR，重跑", pre(REAL, cwd=GW), "allow")
check("換標題要重新提示", pre(mr("another")), "hint: no ticket")
check("同 session，不同 ticket", pre(mr("[AB-99] rules")), "hint: other ticket")
check("同 session，不同 ticket，重跑", pre(mr("[AB-99] rules")), "allow")

for i in (1, 2):
    check("同 ticket 第 %d 次" % i, pre(mr("[AB-10] more")), "block")
check("同 ticket，別的 session", pre(mr("[AB-10] more"), session="s2"), "block")
check("多個 ticket 只要一個相同", pre(mr("[AB-7][AB-10] more"), session="s2"), "block")
check("--fill 用 commit 標題", pre("glab mr create --fill --yes", session="s2"), "block")
check("ticket 要整個相同", pre(mr("[AB-1] x"), session="s2"), "allow")
check("對方標題內文提到的單號不算", pre(mr("[XY-20] x"), session="s2"), "allow")
check("別的 session，不同 ticket", pre(mr("[AB-7] x"), session="s2"), "allow")
check("別的 session，沒有 ticket", pre(mr("x"), session="s2"), "allow")
check("不同 repo，同 ticket", pre(mr("[AB-10] x"), cwd=GW), "allow")
check("-R 指定 repo", pre(mr("[AB-10] x") + " -R group/app-one", cwd=GW), "block")

for cmd in ("ls", "glab mr list", "glab mr update 12 --title '[AB-10] x'", "glab mr create --help",
            "git commit -m 'run glab mr create'", "cat > a.md <<'EOF'\nglab mr create --title '[AB-10] x'\nEOF"):
    check(cmd, pre(cmd), "allow")

opened(None)
check("GitLab 沒回應", pre(mr("[AB-10] x")), "allow")
opened()
check("前一個已合併或關閉", pre(mr("[AB-10] follow-up")), "allow")
hook("PostToolUse", mr("x"), session="s3", response={"stdout": "", "stderr": "422 failed"})
opened(OPEN)
check("開失敗不記", pre(mr("y"), session="s3"), "allow")
print("ok %d cases" % n)
