#!/bin/bash
# Stop hook：本 session 的 repo 主工作區（船長在用的那個）checkout 的分支，
# 若它的 upstream 是被「push」推新的（agent 從別的 worktree 推上去），就把主工作區對齊。
#   - 只落後、工作區乾淨 → reset --keep 到 upstream，submodule 對齊
#   - 只落後、有未提交改動，或與 upstream 分岔 → 擋下這一輪，要 Claude 先 stash／回報再同步
#   - upstream 是被 fetch 更新的（別人推的）→ 不動，那是船長自己的事
input=$(cat)
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
main=$(git -C "$dir" worktree list --porcelain 2>/dev/null | awk '/^worktree /{print substr($0, 10); exit}')
[ -z "$main" ] && exit 0
branch=$(git -C "$main" symbolic-ref --quiet --short HEAD 2>/dev/null) || exit 0
upstream=$(git -C "$main" rev-parse --abbrev-ref --symbolic-full-name "@{u}" 2>/dev/null) || exit 0
head=$(git -C "$main" rev-parse HEAD)
up=$(git -C "$main" rev-parse "@{u}")
[ "$head" = "$up" ] && exit 0
git -C "$main" merge-base --is-ancestor "$up" "$head" && exit 0   # 主工作區領先：船長自己的 commit

last=$(git -C "$main" reflog show --format=%gs -1 "refs/remotes/$upstream" 2>/dev/null)
case "$last" in
  "update by push"*) ;;
  *) exit 0 ;;
esac
# 本機分支在那次 push 之後自己動過（例如 agent 在主工作區 reset 重做）→ 有人正在這裡工作，不碰
up_t=$(git -C "$main" reflog show --date=unix --format=%gd -1 "refs/remotes/$upstream" | sed "s/.*@{\(.*\)}/\1/" 2>/dev/null)
local_t=$(git -C "$main" reflog show --date=unix --format=%gd -1 "refs/heads/$branch" | sed "s/.*@{\(.*\)}/\1/" 2>/dev/null)
[ -n "$local_t" ] && [ -n "$up_t" ] && [ "$local_t" -gt "$up_t" ] && exit 0

dirty=$(git -C "$main" status --porcelain --ignore-submodules=all | grep -v '^??')
if git -C "$main" merge-base --is-ancestor "$head" "$up" && [ -z "$dirty" ]; then
  if git -C "$main" reset --quiet --keep "$up" && git -C "$main" submodule update --quiet 2>/dev/null; then
    printf '{"systemMessage":"已同步主工作區 %s（%s）到 %s"}\n' "$main" "$branch" "${up:0:9}"
  else
    printf '{"systemMessage":"⚠️ 主工作區 %s（%s）自動同步失敗，請手動處理"}\n' "$main" "$branch"
  fi
  exit 0
fi

if [ "$(printf '%s' "$input" | jq -r '.stop_hook_active // false')" = "true" ]; then
  printf '{"systemMessage":"⚠️ 主工作區 %s（%s）仍未對齊 %s，Claude 未處理"}\n' "$main" "$branch" "$upstream"
  exit 0
fi

if [ -n "$dirty" ] && git -C "$main" merge-base --is-ancestor "$head" "$up"; then
  reason="船長主工作區 $main 的 $branch 落後 ${upstream}（被 push 更新到 ${up:0:9}），且有未提交改動。先 git -C $main stash push -m \"captain WIP: …\" 保留改動，再 reset --keep $upstream 並 submodule update，回報同步到的 sha 與 stash 編號。不要丟改動、不要 pop。"
else
  reason="船長主工作區 $main 的 $branch 與 $upstream 分岔（upstream 被 push 改寫到 ${up:0:9}，主工作區有本機 commit）。不要自動處理，先向船長報告分岔的 commit，請他決定。"
fi
jq -n --arg r "$reason" '{decision:"block", reason:$r}'
