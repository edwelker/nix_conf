# nix_conf: rules for agents

This repo is **public** (github.com/edwelker/nix_conf). Anyone can read every file and every commit.

## What belongs here
- Dotfiles: shell, git, vim, tmux, terminal and editor config.
- `Install` and `macsetup.sh`, which set up a new machine.
- Brewfiles and other package lists (`brewfile.*`, `mvenv_reqs.txt`).
- Small general-purpose helpers in `bin/` that anyone could use (the `pp*` pretty-printers, `diffconflicts`).

## What does not
- Tools for AI agents or for work: inbox, verify, cost, cloud login, ticket or wiki helpers, Go tool shims. These live in the owner's private config repo, and its install script links them into `~/bin`.
- AI tool config (rules, skills, agent settings). Same private repo.
- Anything tied to an employer: company, client or coworker names, internal hosts and URLs, ticket ids, work emails, tokens or keys.
- Local paths with a username (`/Users/<name>/`). Use `~` or `$HOME`.

If a new file doesn't clearly fit the first list, ask the owner before adding it.

## Commits
- A lefthook pre-commit guard runs gitleaks, blocks `/Users/<name>/` paths and blocklisted words, and checks the author email. Don't skip it with `--no-verify`.
- Commit locally when a change is done and checked. Confirm each push with the owner.
