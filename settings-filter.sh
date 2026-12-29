#!/bin/bash
# git filter for settings.json (wired up by bootstrap.sh).
# settings-local-only.regex (untracked) marks what stays on this machine. It is matched against
# each hook command, list item and second-level entry (one plugin, one env var); a match hides
# that whole item. `model` always stays local, because every /model switch rewrites it.
# clean:  hide those items from git and remember them in settings-local-only.cache.
# smudge: put them back, so a pull or checkout changes nothing for the running tools.
set -euo pipefail
cache=settings-local-only.cache
re=$(cat settings-local-only.regex 2>/dev/null || true)
[ -n "$re" ] || re='(?!)'
part='
def hit: tojson | test($re);
def want: hit == $local;
def hooks: map_values(map(.hooks |= map(select(.command | want))) | map(select(.hooks != [])))
  | with_entries(select(.value != []));
def part: with_entries(
  if .key == "hooks" then .value |= hooks
  elif (.value | type) == "object" then .value |= with_entries(
    if .key | hit then select($local)
    elif (.value | type) == "array" then
      (.value == [] and ($local | not)) as $keep | .value |= map(select(want)) | select($keep or .value != [])
    else select(.value | want) end)
  else select(.value | want) end);'
case "$1" in
  clean)
    tmp=$(mktemp -d "$cache.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    cat > "$tmp/in"
    jq --indent 2 --arg re "$re" --argjson local true "$part"' (del(.model) | part) + (if .model then {model} else {} end)' "$tmp/in" > "$tmp/out"
    jq --indent 2 --arg re "$re" --argjson local false "$part"' del(.model) | part' "$tmp/in"
    mv "$tmp/out" "$cache" ;;
  smudge)
    [ -s "$cache" ] || cache=/dev/null
    jq --indent 2 --slurpfile p "$cache" '
      def merge($p):
        if type == "object" and ($p | type) == "object" then
          reduce ($p | to_entries[]) as $e (.; .[$e.key] |= if . == null then $e.value else merge($e.value) end)
        elif type == "array" and ($p | type) == "array" then . + $p
        else $p end;
      merge($p[0] // {})' ;;
esac
