# Storage: Markdown files and the vault

## Markdown file format

Each entry is one plain Markdown file at `~/.koda-cli/entries/<slug>.md`: a YAML frontmatter block followed by the raw body. Only top-level files in `entries/` are scanned — subfolders aren't recursed into, so organize with tags rather than filing entries into Obsidian subfolders.

```markdown
---
title: Restart the API deployment
shortcut: k8s-restart
tags:
- k8s
- prod
description: Rollout restart with a service placeholder
created: 2026-07-04 10:30:15
updated: 2026-07-04 10:30:15
uid: a1b2c3d4e5f6a7b8
idx: 7
---
kubectl rollout restart deployment/${svc} -n production
```

- **Frontmatter keys** koda manages: `title`, `shortcut`, `tags`, `description` (human keys), and `created`, `updated`, `uid`, `idx` (machine keys). Every human key is **optional and omitted when empty**, so a bare entry may have almost no frontmatter.
- **The body is stored verbatim.** Only surrounding whitespace is trimmed — no fencing, no escaping. `$1`, `\$(...)`, backticks, and even a `---` line inside the body all survive a round-trip (only the *first* `---…---` block is frontmatter).
- **`uid` is the stable identity.** It is a content-derived hash that never changes and is the key used to merge across machines. The **filename is just a label** — a slug derived from the first available of title → shortcut → tags → description → first body line → datetime. Renaming a file is fine; identity comes from the `uid` in the frontmatter, not the name.
- **Unknown frontmatter keys are preserved.** Add your own Obsidian properties (`type:`, `aliases:`, arbitrary fields) and koda round-trips them untouched.

## Obsidian and external editing

The vault at `~/.koda-cli` is an ordinary folder of Markdown files, so any editor works — but it pairs especially well with **Obsidian**: point an Obsidian vault at `~/.koda-cli` and browse, search, and edit entries as notes. The `.koda/` cache directory is hidden, so it stays out of your way.

koda treats the `.md` files as the source of truth. When you edit an entry in Obsidian or any editor (or an AI agent writes one, or `git pull` brings changes in), koda **reconciles automatically on the next `koda` command** — no import step. New and changed files are picked up; deleted files drop out; a renamed file keeps its identity via `uid`.

Because those edits happen outside koda, an externally-changed entry is marked **`source=remote`** (untrusted) and koda **prompts before `koda x` runs it**, so a silently rewritten command can't execute unattended. Reviewing the entry restores trust:

```bash
koda edit deploy    # opens the .md directly; reviewing it marks source=local
koda x deploy       # no prompt once trusted
```

`koda edit` opens the entry's `.md` in `$EDITOR`, and the act of reviewing it clears the flag back to `local`. (This is the same trust model used for entries arriving via `koda pull`.)

## Store management (`migrate`, `reindex`)

### Migrating from the SQLite store

Older koda versions stored entries in a SQLite database (`~/.local/share/koda/koda.db`). `migrate` reads that database once and writes one Markdown file per entry into the new vault, then builds the cache.

```bash
koda migrate                       # import ~/.local/share/koda/koda.db
koda migrate --from /path/koda.db  # import a database elsewhere
koda migrate -f                    # migrate even if the vault already has entries
```

After migrating, open `~/.koda-cli` in Obsidian or run `koda list` to verify.

### Reindex

The cache (`~/.koda-cli/.koda/cache.db`) is disposable and rebuilt from the `.md` files. If it ever looks stale, rebuild it explicitly:

```bash
koda reindex        # re-parse every .md and rebuild the cache
```

Trust state (`local`/`remote`) is preserved. The `.md` files are the source of truth, so this never loses data.
