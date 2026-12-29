import importlib.util, os

spec = importlib.util.spec_from_file_location(
    "check_base_fresh", os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-base-fresh.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

CASES = [
    ("git push", "."),
    ("git push -u origin feat/x", "."),
    ("git fetch", "."),
    ("git fetch --all --prune", "."),
    ("git checkout -b x", "."),
    ("git switch -c x origin/staging", "."),
    ("git branch x", "."),
    ("git worktree add ../wt", "."),
    ("git worktree add -b x ../wt origin/master", "."),
    ("git -C /r checkout -b x", "/r"),
    ("git -C /r fetch", "/r"),
    ("cd /a && git push", "/a"),
    ("cd /a && git -C b push", "/a/b"),
    ("cd /a && git -C /c push", "/c"),
    ("cd a && cd b && git push", "a/b"),
    ("git status && git -C /r push", "/r"),
    ("git branch -D x", None),
    ("git branch -a", None),
    ("git checkout master", None),
    ("git worktree list", None),
    ("git worktree remove ../wt-y", None),
    ("git fetch-pack origin", None),
    ("git status", None),
    ("ls -la", None),
]

for cmd, want in CASES:
    got = m.parse(cmd)
    assert got == want, f"{cmd!r}: got {got!r}, want {want!r}"
print(f"ok {len(CASES)} cases")
