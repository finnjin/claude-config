#!/usr/bin/env python3
"""一個 MR 只裝一張 ticket，一張 ticket 只開一個 MR：第二次 `glab mr create` 時擋下或提示。

PreToolUse：
    if 標題有 ticket && 這個 repo 有同 ticket 的 MR 開著:            deny（每次都擋，不分 session）
    elif 這個 session 在這個 repo 開過 MR && 還開著 && !提示過同標題:  deny 一次，附 hint
    else:                                                            放行
PostToolUse：MR 開成功 => 記下 (session, repo, iid)

「還開著」一律問 GitLab。判斷不了（認不出 repo、GitLab 沒回應）就放行。

ponytail: 只認直接下的 `glab mr create|new`；包進腳本、`glab api` POST、git push -o 都看不到。
輸出裡沒有 MR 網址時記不到，要擋得更緊再改成開完回頭問 GitLab。
"""
import json, os, re, subprocess, sys, urllib.parse

STATE = os.path.expanduser("~/.claude/state/one-mr")
CREATE = re.compile(r"(?:^|[;&|(\n])\s*(?:\w+=\S+\s+)*(?:rtk\s+(?:bypass\s+)?)?glab\s+mr\s+(?:create|new)\b(?P<args>.*)", re.S)
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*)\n.*?\n[ \t]*\3(?=[\s)\"']|$)", re.S)
WORD = r"(\"(?:[^\"\\]|\\.)*\"|'[^']*'|[^\s;&|]+)"
TICKET = re.compile(r"\[([A-Z][A-Z0-9]*-\d+)\]")  # 只認方括號，標題內文提到的單號不算
URL = re.compile(r"https?://[^/\s\"]+/([\w./-]+?)/-/merge_requests/(\d+)")


def run(args, cwd=None):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def parse(command, cwd):
    """回傳 (目錄, -R 指定的 repo, 標題)；不是開 MR 的指令回 None。"""
    cmd = HEREDOC.sub(r"\1", command)
    m = CREATE.search(cmd)
    if not m or re.search(r"\s(?:--help|-h)\b", m["args"].split("\n")[0]):
        return None
    before, args = cmd[:m.start()], m["args"]
    env = {k: v.strip("\"'") for k, v in re.findall(r"(?:^|[;&|\s])(\w+)=" + WORD, before)}
    d = cwd
    for c in re.findall(r"(?:^|[;&|(\n])\s*cd\s+" + WORD, before):
        c = re.sub(r"\$\{?(\w+)\}?", lambda v: env.get(v[1], v[0]), c.strip("\"'"))
        d = os.path.join(d, os.path.expanduser(c))
    repo = re.search(r"\s(?:-R|--repo)[ =]" + WORD, args)
    title = re.search(r"\s(?:-t|--title)[ =]" + WORD, args)
    return d, repo and repo[1].strip("\"'"), title and title[1][1:-1] if title and title[1][0] in "\"'" else title and title[1]


def project(d, repo):
    url = repo or run(["git", "-C", d, "remote", "get-url", "origin"])
    return re.sub(r"^(?:\w+://[^/]+/|[^/@]+@[^:]+:)|\.git/?$", "", url)


def load(session):
    try:
        with open(os.path.join(STATE, session + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(session, state):
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, session + ".json"), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)


def pre(p, session, d, repo, title):
    proj = project(d, repo)
    if not proj:
        return
    out = run(["glab", "api", "projects/%s/merge_requests?state=opened&scope=created_by_me&per_page=100"
               % urllib.parse.quote(proj, safe="")], d if os.path.isdir(d) else None)
    try:
        opened = json.loads(out)
    except ValueError:
        return
    title = title or run(["git", "-C", d, "log", "-1", "--format=%s"])  # --fill 用最後一個 commit 當標題
    state = load(session)
    mine = state.setdefault(proj, {"mrs": [], "hinted": []})
    want = set(TICKET.findall(title))
    same = [m for m in opened if want & set(TICKET.findall(m["title"]))]
    own = [m for m in opened if m["iid"] in mine["mrs"]]
    if same:
        why, tail = same, "是同一張 ticket。先 fetch，把改動併進那個分支並更新 MR 說明；不要另開，也不要回頭問船長要放哪。這個指令每次都會被擋。"
    elif own and title not in mine["hinted"]:
        why = own
        tail = ("是不同 ticket，不要混進同一個 MR。這張 ticket 是船長交辦的，就重跑這個指令（標題不變會放行）；"
                "是你自己衍生出來的，就不要另開單，併進原本的 MR。" if want else
                "這個 MR 沒有 ticket。是衍生的改動，就併進那個分支；船長明確說要另開，才重跑這個指令（標題不變會放行）。")
        mine["hinted"].append(title)
        save(session, state)
    else:
        return
    mrs = "、".join("!%d（分支 %s）" % (m["iid"], m["source_branch"]) for m in why)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason":
            "%s 已有 %s 開著。%s整條指令都沒有執行，前面的 commit／push 要另外跑。" % (proj, mrs, tail),
    }}, ensure_ascii=False))


def post(p, session):
    hits = URL.findall(json.dumps(p.get("tool_response"), ensure_ascii=False))
    if not hits:
        return
    proj, iid = hits[-1]
    state = load(session)
    mine = state.setdefault(proj, {"mrs": [], "hinted": []})
    if int(iid) not in mine["mrs"]:
        mine["mrs"].append(int(iid))
        save(session, state)


def main():
    p = json.load(sys.stdin)
    command = (p.get("tool_input") or {}).get("command") or ""
    if "glab" not in command:
        return
    parsed = parse(command, p.get("cwd") or os.getcwd())
    if not parsed:
        return
    if p.get("hook_event_name") == "PostToolUse":
        post(p, p["session_id"])
    else:
        pre(p, p["session_id"], *parsed)


if __name__ == "__main__":
    main()
