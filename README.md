# CheatCore Discord Bot (GitHub Actions 24/7)

This repo runs the CheatCore Discord bot on GitHub Actions, so it does not run on your PC.

## How it works

- `on: push` starts the bot on every new commit (except commits with `[skip ci]`).
- `schedule: cron '0 */4 * * *'` keeps a run queued 24/7.
- Each run stays online about 5 hours, then saves `data.json` back to the repo.
- `config.json` is built at runtime from the repo secret `DISCORD_TOKEN`.

## Secrets

- `DISCORD_TOKEN` — the Discord bot token (never commit it).

## Manual start

Actions tab → "CheatCore Discord Bot" → Run workflow.
