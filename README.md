# koda-cli

[![CI](https://github.com/ngt22/koda-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/ngt22/koda-cli/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](https://github.com/ngt22/koda-cli/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/ngt22/koda-cli/blob/main/LICENSE)

A **text store** for the terminal. Save any text — commands, paths, templates, notes — to **plain Markdown files** and recall it instantly by index, shortcut, or fuzzy search. Every entry is a human- and AI-readable `.md` you can open in any editor or **Obsidian**. Saved entries can be executed as shell commands, making koda a **terminal launcher**. Sync via a private Git repository — plain `git` on the `.md` files, readable and editable on GitHub — to share the same store across machines, giving you a **cross-machine clipboard** that works from any terminal. Built with Python, Typer, and Rich.

## Why koda?

- **One store for text *and* commands.** Snippet managers store commands; note tools store text. koda does both, then lets you `exec` any entry as a shell command — with `${KEY}` / `$1` variable substitution at call time.
- **Recall is instant and scriptable.** Reach any entry by numeric index, a memorable shortcut, or fuzzy `pick` (fzf). `raw` emits body-only text for pipes and `$(...)`, and `--json` feeds `jq`.
- **Your data is just Markdown.** Every entry is a plain `.md` file (YAML frontmatter + raw body) under `~/.koda-cli/entries/`. Open the folder in Obsidian, edit a file in any editor, or let an AI agent read and write it — koda picks up the changes on the next command. No database to export from; nothing locked in.
- **Your store follows you.** A private Git repo syncs the same `.md` files to every machine — a cross-machine clipboard for the terminal. Sync is ordinary `git` on files, so the entries are readable and editable straight from GitHub.

**Who it's for:** terminal-native developers, SREs, and DevOps folks who retype the same commands, paths, and templates across hosts.

koda sits between a snippet manager and a note tool: it keeps arbitrary text the way a note tool does, but every entry stays runnable the way a snippet manager's are — one store, recalled by index or name and executed in place.

**What koda gives you, at a glance:**

| Capability | How (koda) |
|---|---|
| Store arbitrary text | `add` — arguments, stdin, or `$EDITOR` |
| Run any entry as a command | `exec` / `pick -x` |
| Fuzzy interactive pick | `pick` (fzf) |
| Variable substitution | `-V` — `${KEY}` / `$1` |
| Shortcut & index recall | numeric `idx` or `-s` shortcut |
| Cross-machine sync | `push` / `pull` via your own Git repo |
| Storage | Plain Markdown files (Obsidian / editor / AI friendly) |
| Shell-friendly output | `raw`, `--json` |

## Features

**Core**

- **Save and recall**: `add`, `list`, `show`, `edit`, `pick`, `remove` — all with one-letter aliases. Save any text and retrieve it instantly by index, shortcut, or fuzzy search.
- **Flexible input**: Arguments, heredocs, pipes, or `$EDITOR`.
- **Shortcuts**: Assign a memorable string alias to any entry and use it in place of a numeric index.
- **Tags**: Classify, filter, and batch-edit entries with multiple tags.
- **Shell-friendly output**: `raw` prints body-only text for pipes, `eval`, and scripts.

**Convenient features**

- **Launcher**: Run any saved command with `exec` or `pick`, with variable substitution at call time.
- **Command substitution**: Embed stored values directly in any command — `curl http://$(koda r web-ip):8080/healthz`, `tail -f $(koda r log-path)`.
- **Variable substitution**: Expand `${KEY}` and `$1 $2 ...` placeholders at recall time with `-V`.

**Other**

- **Markdown-native storage**: Each entry is a plain `.md` file (`~/.koda-cli/entries/<slug>.md`) with YAML frontmatter and a verbatim body — editable in Obsidian, any editor, or by an AI agent. SQLite is only a hidden, disposable cache (`~/.koda-cli/.koda/cache.db`), rebuilt from the files.
- **Cross-machine sync**: The vault is itself a git repo; `push`/`pull` sync the `.md` entries via a private repository — the same store on every machine.
- **Display index**: Stable `uid` (first 16 hex chars of SHA1 over content + creation timestamp) plus user-controlled `idx`. Reorder with `move`/`swap`; close gaps with `compact`.
- **uid collision caveat**: The `uid` is derived from content + creation time (second granularity), so two entries created in the same second with identical content share a `uid` and merge into one entry during Git sync. Avoid creating identical entries within the same second if you rely on sync.
- **Editor-friendly**: Data under `~/.koda-cli/` (open it in Obsidian), config under `~/.config/koda/`.
- **Configurable defaults**: Persist preferences in `~/.config/koda/config.toml`.

## In action

![koda demo: save commands, list them, then run one by shortcut with a variable](assets/demo.gif)

**Save a verbose command and run it by name:**

```bash
# Save the verbose command once
koda a "git log --oneline --graph --decorate --all" -t git -s glog

# From now on, just:
koda x 1        # run by index
koda x glog     # or by shortcut
koda p -x       # or pick interactively with fzf and execute
```

→ [More examples](EXAMPLES.md)

## Quick reference

### Subcommands

Grouped the same way as `koda --help`.

**Core**

| Command | Alias | Description |
|---|---|---|
| [`add`](docs/commands.md#add) | `a` | Save a new entry |
| [`remove`](docs/commands.md#remove) | `d` | Delete entries |
| [`copy`](docs/commands.md#copy) | `c` | Duplicate an entry |
| [`edit`](docs/commands.md#edit) | `e` | Open entry in `$EDITOR` |
| [`list`](docs/commands.md#list) | `l` | List and filter entries |
| [`show`](docs/commands.md#show) | `s` | Display entry with full metadata |
| [`raw`](docs/commands.md#raw--body-only-output) | `r` | Print entry body to stdout |
| [`tag`](docs/commands.md#tag) | `t` | Batch-add or remove tags |
| [`exec`](docs/commands.md#execute-exec--run-a-saved-command) | `x` | Run a saved entry as a shell command |
| [`pick`](docs/commands.md#pick--interactive-launcher-fzf) | `p` | Interactive selector (requires fzf) |

**Git sync**

| Command | Alias | Description |
|---|---|---|
| [`push`](docs/sync.md#push-and-pull) | — | Commit & push the vault's `.md` entries (`-n` previews without writing) |
| [`pull`](docs/sync.md#push-and-pull) | — | Pull `.md` entries and reconcile the cache |
| [`diff`](docs/sync.md#push-and-pull) | — | Read-only local-vs-remote check with action hints |

**Data**

| Command | Alias | Description |
|---|---|---|
| [`migrate`](docs/storage.md#migrating-from-the-sqlite-store) | — | One-time import of a legacy `koda.db` → `.md` files |
| [`reindex`](docs/storage.md#reindex) | — | Rebuild the cache from the `.md` files |

**Index**

| Command | Alias | Description |
|---|---|---|
| [`move`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `m` | Move entry to a display index |
| [`shift`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `h` | Shift entries up or down by N |
| [`swap`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `w` | Swap display positions of two entries |
| [`compact`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `k` | Reassign indices to 0..n-1 |

**Config**

| Command | Alias | Description |
|---|---|---|
| [`config`](docs/commands.md#configuration-config) | `g` | Read/write configuration |
| [`update`](#update) | — | Update koda to the latest version (uv / pipx / pip) |

Single-letter aliases are reserved and cannot be used as entry shortcuts.

### Options

| Option | Description |
|---|---|
| `-s` / `--shortcut` | Assign a memorable alias to an entry |
| `-t` / `--tag` | Assign tags (on `add`) or filter by tag |
| `--title` | Assign a human-readable display label (on `add`; editable via `edit`) |
| `-V` / `--var` | Variable substitution at recall time |

## Installation

**Requirements:** Python 3.10+ on Linux or macOS. `fzf` is optional and only needed for the interactive `pick` command.

koda is not on PyPI — install it straight from the Git repository:

```bash
# uv (recommended)
uv tool install "git+https://github.com/ngt22/koda-cli.git"

# pipx
pipx install "git+https://github.com/ngt22/koda-cli.git"
```

To pin a release, append a tag such as `@v0.4.0` (see [tags](https://github.com/ngt22/koda-cli/tags)).

## Update

koda can update itself — `koda --update` (or `koda update`) detects how it was
installed (uv tool, pipx, or pip) and runs the matching upgrade command. The
commands below are the manual equivalent and remain available as a fallback.

```bash
# uv
uv tool upgrade koda-cli

# pipx
pipx upgrade koda-cli
```

Coming from the older SQLite-based koda? See [Migrating from the SQLite store](docs/storage.md#migrating-from-the-sqlite-store) to import your old SQLite database into the new Markdown vault.

## Uninstall

```bash
# uv
uv tool uninstall koda-cli

# pipx
pipx uninstall koda-cli
```

Data (`~/.koda-cli/`) and config (`~/.config/koda/`) are not removed by the tool manager. Delete them manually if you want a full cleanup.

## Documentation

| Topic | Page |
|---|---|
| Every command and option, recommended shell aliases | [docs/commands.md](docs/commands.md) |
| Markdown entry format, Obsidian, `migrate`, `reindex` | [docs/storage.md](docs/storage.md) |
| `config.toml` keys and environment variables | [docs/configuration.md](docs/configuration.md) |
| Multi-machine sync over Git | [docs/sync.md](docs/sync.md) |
| Threat model and mitigations | [docs/security.md](docs/security.md) |
| Examples by domain (Git, Docker, cloud, ops, LLM) | [EXAMPLES.md](EXAMPLES.md) |

## Development

```bash
uv sync                       # editable install of the project + dev tools
uv run pytest                 # run the test suite
uv run ruff check src tests   # lint
uv run ruff format src tests  # auto-format
```

Lint and format are configured under `[tool.ruff]` in `pyproject.toml`
(line length 100; rule sets `E`, `F`, `I`, `UP`).

Optionally install the [pre-commit](https://pre-commit.com) hooks so lint,
format, and whitespace checks run automatically before each commit:

```bash
uvx pre-commit install        # set up the git hook (one time)
uvx pre-commit run --all-files  # run all hooks on demand
```

## License

MIT (c) 2026 ngt22
