#!/bin/bash
# git filter for settings.json (wired up by bootstrap.sh).
# clean:  drop `model` (every /model switch rewrites it) and whatever settings.private.json lists.
# smudge: merge settings.private.json back, so a pull does not lose it.
set -euo pipefail
private=settings.private.json
[ -f "$private" ] || private=/dev/null
case "$1" in
  clean)
    jq --indent 2 --slurpfile p "$private" '
      ($p[0] // {}) as $p
      | del(.model)
      | delpaths([$p | paths(type != "object")])
      | reduce ([$p | paths(type == "object")] | sort_by(-length))[] as $o
          (.; if getpath($o) == {} then delpaths([$o]) else . end)' ;;
  smudge)
    jq --indent 2 --slurpfile p "$private" '. * ($p[0] // {})' ;;
esac
