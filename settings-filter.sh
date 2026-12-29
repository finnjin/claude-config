#!/bin/bash
# git filter for settings.json (wired up by bootstrap.sh).
# clean:  drop `model` (every /model switch rewrites it), whatever settings.private.json lists,
#         and hooks whose command matches its `localHooks` regex (installed by other tools).
# smudge: put all of that back, so a pull or checkout changes nothing for the running tools.
set -euo pipefail
private=settings.private.json
live=settings.live.json   # last settings.json seen by clean; smudge restores model and hooks from it
[ -f "$private" ] || private=/dev/null
case "$1" in
  clean)
    tmp=$(mktemp "$live.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    cat > "$tmp"
    jq --indent 2 --slurpfile p "$private" '
      ($p[0] // {}) as $all | ($all | del(.localHooks)) as $p
      | del(.model)
      | delpaths([$p | paths(type != "object")])
      | reduce ([$p | paths(type == "object")] | sort_by(-length))[] as $o
          (.; if getpath($o) == {} then delpaths([$o]) else . end)
      | if $all.localHooks and .hooks then .hooks |= (
          map_values(map(.hooks |= map(select((.command // "") | test($all.localHooks) | not)))
                     | map(select(.hooks != [])))
          | with_entries(select(.value != [])))
        else . end' "$tmp"
    mv "$tmp" "$live" ;;
  smudge)
    [ -f "$live" ] || live=/dev/null
    jq --indent 2 --slurpfile p "$private" --slurpfile l "$live" '
      ($p[0] // {}) as $all | ($l[0] // {}) as $l
      | . * ($all | del(.localHooks))
      | if $l.model then .model = $l.model else . end
      | if $all.localHooks then
          reduce ($l.hooks // {} | to_entries[]) as $e (.;
            [$e.value[] | .hooks |= map(select((.command // "") | test($all.localHooks))) | select(.hooks != [])] as $mine
            | if $mine == [] then . else .hooks[$e.key] += $mine end)
        else . end' ;;
esac
