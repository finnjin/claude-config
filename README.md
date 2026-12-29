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
- Employer-specific settings: `settings.private.json`, see below.
- Machine and account state: `settings.local.json`, `memory/`, `projects/`,
  `~/.codex/auth.json`, and the bridge's `state.json` / `backups/` / `logs/`
  (those stay in `~/.codex/harness-sync/`).

`.gitignore` is a whitelist: everything is ignored, tracked paths are opted in
one by one. Add a `!path` rule when you want something version-controlled.

## Private settings

This repo is public and only holds what is useful outside any one employer.
Internal URLs, company plugins and local paths stay in `settings.json`, where
Claude Code reads them, and are listed again in `settings.private.json`
(untracked, same shape). Claude Code does not read that file; it only tells the
git filter what to drop:

```json
{
  "permissions": { "additionalDirectories": ["/Users/me/work"] },
  "localHooks": "/\\.some-ide/"
}
```

`localHooks` is the one extra key: a regex for hook commands that an IDE or
other tool installs by itself. That tool depends on this config, not the other
way round, so its hooks keep running locally but never reach git.

`settings-filter.sh` is a git filter that drops those keys, plus `model`, from
every commit and diff of `settings.json`, and puts them back on checkout or pull
(from `settings.live.json`, an untracked copy it maintains).
After editing `settings.private.json` or the filter, run
`git add --renormalize settings.json`; a plain `git add` skips the unchanged file.
After a `/model` switch `git status` may still list `settings.json` while
`git diff` is empty; a SessionStart hook clears that.
