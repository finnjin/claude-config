# claude-config

Personal Claude Code + Codex harness: doctrine, settings, statusline, and the
Codex bridge that shares them with `codex`.

## New machine

```sh
git clone git@github.com:finnjin/claude-config.git ~/.claude
bash ~/.claude/bootstrap.sh
```

`bootstrap.sh` is idempotent. It renders `~/.codex/hooks.json` from
`codex/hooks.json.tmpl`, merges the portable sections of
`codex/config.toml.snippet` into `~/.codex/config.toml` without touching the
machine's own `[projects.*]` trust list, links `~/.codex/AGENTS.md` to
`CLAUDE.md`, and runs `codex/harness-sync/sync.py` to link `~/.agents/skills`
and generate `~/.codex/agents/*.toml` adapters for any local agent definitions.

## What is not in here

- `skills/`, `agents/`, `scripts/`, `prompts/` — work content; distributed
  separately (team registry / local only). `bootstrap.sh` creates an empty
  `skills/` so the Codex link never dangles; the bridge picks contents up as
  they appear.
- Employer-specific settings and `settings-local-only.regex`, see below.
- Machine and account state: `settings.local.json`, `memory/`, `projects/`,
  `~/.codex/auth.json`, and the bridge's `state.json` / `backups/` / `logs/`
  (those stay in `~/.codex/harness-sync/`).

`.gitignore` is a whitelist: everything is ignored, tracked paths are opted in
one by one. Add a `!path` rule when you want something version-controlled.

## What stays local in settings.json

This repo is public and only holds what is useful outside any one employer.
Every setting lives in `settings.json`. A one-line regex in
`settings-local-only.regex` (untracked) says which items never reach git, such
as internal URLs, local paths, and hooks an IDE installs by itself:

```
corp\.example|/Users/|/\.some-ide/
```

`settings-filter.sh` is a git filter that hides each matching hook, list item,
plugin or env var, plus `model`, from commits and diffs, and puts them back on
checkout or pull. After editing the regex or the filter, run
`git add --renormalize settings.json`; a plain `git add` skips the unchanged file.
A pre-commit hook stops when a commit adds a file, a `settings.json` item or a
line matching the regex, lists them, and says how to continue.
After a `/model` switch `git status` may still list `settings.json` while
`git diff` is empty; a SessionStart hook clears that.
