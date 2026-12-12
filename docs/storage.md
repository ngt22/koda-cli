# Storage: Markdown files and the vault

The **vault** is the folder `$XDG_DATA_HOME/koda`, which is `~/.local/share/koda` when `XDG_DATA_HOME` is unset (change it with `vault.path` or `KODA_VAULT_PATH`, see [Configuration](configuration.md)). If `~/.koda-cli`, the default before 0.7.0, already exists, koda keeps using it; to switch, move it (`mv ~/.koda-cli ~/.local/share/koda`) or set `vault.path`. The rest of the docs write the default as `~/.local/share/koda`. It holds two things:

| Path | Contents |
|---|---|
| `entries/*.md` | One Markdown file per entry. The files are the source of truth and the part that [Git sync](sync.md) carries between machines. |
| `.koda/cache.db` | A SQLite cache that koda rebuilds from the files, plus this machine's review state (`source`, explained under [Obsidian and external editing](#obsidian-and-external-editing)). It is never synced. |

Every koda command first brings the cache in line with the files, so a change made by an editor, a script or `git pull` is picked up without an import step.

## Markdown file format

Each entry is one plain Markdown file at `~/.local/share/koda/entries/<slug>.md`: a YAML frontmatter block followed by the raw body. Only top-level files in `entries/` are scanned — subfolders aren't recursed into, so organize with tags rather than filing entries into Obsidian subfolders.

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
- **The body is everything after the frontmatter, byte for byte** — no fencing, no escaping. `$1`, `\$(...)`, backticks, and even a `---` line inside the body all survive a round-trip (only the *first* `---…---` block is frontmatter). Whether surrounding whitespace is trimmed depends on how the text arrives: `koda add` trims text read from stdin or `$EDITOR` and keeps argument text exactly as given, while a file saved from an editor (`koda edit`, Obsidian) keeps the final newline the editor writes. `koda raw` prints the body as stored; `koda exec` trims it before running.
- **`uid` is the stable identity.** It is computed once, when the entry is created (the first 16 hex characters of a SHA-1 over the content and the creation time), and it stays the same when you later edit the body. koda uses it to follow an entry across file renames and to remember which entries you have reviewed. The **filename is just a label** — a slug derived from the first available of title → shortcut → tags → description → first body line → datetime. Renaming a file is fine; identity comes from the `uid` in the frontmatter, not the name.
- **Two entries saved in the same second with identical content get the same `uid`**, because the creation time is kept to the second. Both files are written, but only one entry shows up, and koda warns on every command until you delete one of the two files or change the `uid` in one of them by hand. Scripts that save the same text repeatedly should leave a second between saves.
- **Unknown frontmatter keys are preserved.** Add your own Obsidian properties (`type:`, `aliases:`, arbitrary fields) and koda keeps their keys and values. `koda show` lists them under the tags, and `--json` returns them as `props`. The frontmatter is re-serialized whenever koda rewrites a file (`koda edit`, `koda tag`, an index change), so YAML comments are dropped and key order or list style may change.

### Writing an entry file by hand

Any `.md` file placed in `entries/` becomes an entry on the next koda command, which makes the vault easy to feed from an editor, a script or an AI agent. Body text alone is enough; add frontmatter only for the fields you want:

```markdown
---
title: Restart the API deployment
shortcut: k8s-restart
tags: [k8s, prod]
---
kubectl rollout restart deployment/${svc} -n production
```

- **Leave out `uid`, `idx`, `created` and `updated`.** koda fills them in and rewrites the file. Never copy a `uid` from another entry or change an existing one: two files with the same `uid` show up as a single entry.
- **`tags`** may be a YAML list or one comma-separated string.
- **The entry starts unreviewed** (`source=remote`), like any file koda did not write itself: `koda x` asks before running it until you review it with `koda edit`.
- **Shortcuts are not checked here.** `koda add -s` rejects a reserved or duplicate shortcut, but a `shortcut:` typed into a file is taken as is. If another entry already uses it, one of the two silently loses it.

## Templates

A template is an entry with `type: template`. `fields` lists what `koda add --from` asks, `output` sets the new entry's frontmatter, and the body is the text to fill in:

```markdown
---
title: SSH host
shortcut: ssh-host
type: template
fields:
- {key: host, ask: "Host alias", required: true}
- {key: port, ask: "Port", default: "22"}
- {key: jump, ask: "ProxyJump (blank for none)"}
output:
  title: "ssh ${host}"
  shortcut: "ssh-${host}"
  tags: [ssh]
---
Host ${host}
    Port ${port}
    ProxyJump ${jump}
```

| Field key | Meaning |
|---|---|
| `key` | Name used as `${key}` (letters, digits, `_`). Required |
| `ask` | The question; defaults to `key` |
| `default` | Value taken on Enter, or when there is no terminal. Plain text: nothing is executed |
| `required` | `true` refuses an empty answer |
| `kind` | `text` (default), `multiline` (opens `$EDITOR`), `checklist` (each line becomes `- [ ] line`), `date` (`today` becomes the date), `choice` (one of `choices: [...]`) |

| Output key | Meaning |
|---|---|
| `title`, `shortcut`, `description` | Text with `${key}` placeholders |
| `tags` | List of tags, placeholders allowed |
| `type` | The new entry's `type` (e.g. `song`, `list`) |
| `props` | Field keys whose answers are also stored as frontmatter properties (empty answers are skipped) |

- Only declared keys are replaced, plus `${_date}` (today, `YYYY-MM-DD`) and `${_now}` (date and time). Any other `${VAR}` stays as written, ready for `koda x -V VAR=...`.
- A line whose placeholders are all empty answers is dropped, so an unset optional field does not leave `ProxyJump ` behind.
- The built-in templates are the files in `koda/builtin_templates/` of the installed package; `koda edit <name>` copies one into the vault so you can change it.

## Obsidian and external editing

The vault at `~/.local/share/koda` is an ordinary folder of Markdown files, so any editor works — but it pairs especially well with **Obsidian**: point an Obsidian vault at `~/.local/share/koda` and browse, search, and edit entries as notes. The `.koda/` cache directory is hidden, so it stays out of your way.

koda treats the `.md` files as the source of truth. When you edit an entry in Obsidian or any editor (or an AI agent writes one, or `git pull` brings changes in), koda **reconciles automatically on the next `koda` command** — no import step. New and changed files are picked up; deleted files drop out; a renamed file keeps its identity via `uid`.

Because those edits happen outside koda, an entry whose **body** was changed outside koda — or that was created there — is marked **`source=remote`** (untrusted) and koda **prompts before `koda x` runs it**, so a silently rewritten command can't execute unattended. Despite its name, `source=remote` does not say where the entry came from. It means *not reviewed on this machine yet*, whether the change arrived through `koda pull`, an edit in Obsidian or a file written by a script, and the prompt reads "synced from a remote" in every one of these cases. Reviewing the entry restores trust:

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

The database sits in the default vault folder itself. It stays there untouched, and `koda push` adds `/koda.db` to the vault's `.gitignore` so it is never synced. Delete it once you have checked the migration.

After migrating, open `~/.local/share/koda` in Obsidian or run `koda list` to verify.

### Reindex

The cache (`~/.local/share/koda/.koda/cache.db`) is rebuilt from the `.md` files. If it ever looks stale, rebuild it explicitly:

```bash
koda reindex        # re-parse every .md and rebuild the cache
```

`koda reindex` keeps the trust state (`local`/`remote`). The `.md` files are the source of truth, so entries are never lost. The review state, however, exists only in the cache: if you delete `.koda/` by hand, every entry comes back unreviewed (`source=remote`) and `koda x` asks again until you review each one with `koda edit`.
