#!/bin/bash
# SessionStart hook: keep a local-only CodeGraph index for the folder this session opened in.
# Git repo or worktree -> its root. Other folder -> only if it directly holds git repos.
# An index built by an older engine is rebuilt, unless it never finished (too big, or still running). If another session holds the write lock,
# the rebuild fails quietly and the next session start tries again.
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
if ! root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null); then
  compgen -G "$dir/*/.git" >/dev/null || exit 0
  root=$dir
fi
if [ -e "$root/.codegraph" ]; then
  codegraph status "$root" --json 2>/dev/null | jq -e '.index | .reindexRecommended and .state != "indexing"' >/dev/null || exit 0
  set -- index --quiet
else
  set -- init --yes --local-only
fi
nohup codegraph "$@" "$root" >/dev/null 2>&1 </dev/null &
