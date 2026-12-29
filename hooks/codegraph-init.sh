#!/bin/bash
# SessionStart hook: build a local-only CodeGraph index for the folder this session opened in.
# Git repo or worktree -> its root. Other folder -> only if it directly holds git repos.
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
if ! root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null); then
  compgen -G "$dir/*/.git" >/dev/null || exit 0
  root=$dir
fi
[ -e "$root/.codegraph" ] && exit 0
nohup codegraph init --yes --local-only "$root" >/dev/null 2>&1 </dev/null &
