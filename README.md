# koda-cli

[![CI](https://github.com/ngt22/koda-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/ngt22/koda-cli/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](https://github.com/ngt22/koda-cli/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/ngt22/koda-cli/blob/main/LICENSE)

koda is a **text store for the terminal**, for anyone who keeps retyping the same commands, paths and templates across hosts: save any text, get it back by index, shortcut or fuzzy search, and run it as a shell command with variables filled in at call time. Every entry is a plain Markdown file under `~/.local/share/koda/entries/`, so the same store opens in any editor or **Obsidian**, can be read and written by an AI agent, and syncs between machines through a private Git repository.

![koda demo: save a git log command and a template, list them, then run both by shortcut](assets/demo.gif)

## Installation

**Requirements:** Python 3.10+ and `git` (used to install koda and for sync) on Linux or macOS. `fzf` is optional and only needed for the interactive `pick` command.

koda is not on PyPI — install it straight from the Git repository:

```bash
# uv (recommended)
uv tool install "git+https://github.com/ngt22/koda-cli.git"

# pipx
pipx install "git+https://github.com/ngt22/koda-cli.git"
```

This installs the current `main` branch. To install the latest beta release instead, pin it to its [tag](https://github.com/ngt22/koda-cli/tags), for example `uv tool install "git+https://github.com/ngt22/koda-cli.git@v0.8.3"`. Tags before `v0.6.0` are the previous SQLite version.

[Update](#update) and [Uninstall](#uninstall) are described further down.

## Quick start

These commands work as they are on a fresh install:

```bash
koda a "ls -lah" -s ll -t files      # save a command under the shortcut `ll`, tagged `files`
koda l                               # list what is stored (the first entry gets index 0)
koda x ll                            # run it by shortcut; `koda x 0` runs it by index
koda r ll                            # print the text only, for pipes and $(...)

koda a 'echo "Hello, ${name}!"' -s hi
koda x hi -V name=world              # placeholders are filled in at call time: Hello, world!

ls ~/.local/share/koda/entries/      # each entry is a Markdown file: hi.md  ll.md
```

Next: `koda p -x` picks an entry with fzf and runs it, `koda e ll` opens the entry's file in `$EDITOR`, and `koda push` / `koda pull` sync the vault through Git. [More examples](EXAMPLES.md) cover Git, Docker, cloud, ops and local LLM use.

## What koda does

| You want to | How |
|---|---|
| Save text from an argument, a pipe, a heredoc or `$EDITOR` | [`add`](docs/commands.md#add) |
| Fill in a template (an SSH host, a song, a daily report…) one question at a time | [`add --from`](docs/commands.md#templates---from) with 18 built-in templates |
| Find it again by index, shortcut, tag, substring or fuzzy search | [`list`](docs/commands.md#list), [`show`](docs/commands.md#show), [`pick`](docs/commands.md#pick--interactive-launcher-fzf) (fzf) |
| Run an entry as a shell command, filling `${KEY}` / `$1` at call time | [`exec`](docs/commands.md#execute-exec--run-a-saved-command) with [`-V`](docs/commands.md#variable-substitution--v----var) |
| Drop a stored value into another command | [`raw`](docs/commands.md#raw--body-only-output) prints the body only: `curl http://$(koda r web-ip):8080/healthz` |
| Keep entries organised | [Shortcuts](docs/commands.md#shortcuts--s----shortcut), [tags](docs/commands.md#tags--t--t), and [indices you can rearrange](docs/commands.md#reorder-entries-move-swap-shift-compact) |
| Edit entries outside koda | Each entry is a `.md` file (YAML frontmatter + body). Use any editor, Obsidian or an AI agent; koda picks the change up on the next command ([Storage](docs/storage.md)) |
| Use the same store on every machine | [`push` / `pull`](docs/sync.md): plain `git` on the files, through your own private repository |
| Drive it from a script or an AI agent | `raw`, `--json` and documented exit codes ([Scripting](docs/scripting.md)) |
| Change the defaults, e.g. make `koda ll` run the entry | `~/.config/koda/config.toml`, `koda g set defaults.cmd exec` ([Configuration](docs/configuration.md)) |

> Entries are plaintext. Keep passwords and tokens out of koda, and keep the sync repository private.

## Templates

`koda add --from` fills a template in and saves the result as a new entry — each field is asked in turn, or answered with `-V KEY=VALUE`:

```bash
koda a --from ssh-host -V host=pi2 -V hostname=192.168.1.20   # saved without asking
koda a --from commit -n                    # print the entry instead of saving it
koda l --templates                         # your templates, then the built-ins
koda e ssh-host                            # copy a built-in into the vault and customize it
```

18 built-ins ship with koda: `todo`, `ssh-host`, `systemd-unit`, `compose-service`, `cron`, `issue`, `pr`, `commit`, `prompt`, `daily`, `meeting`, `journal`, `workout`, `travel`, `recipe`, `song`, `movie`, `book`. Your own templates are entries with `type: template`, and one whose shortcut matches a built-in's name overrides that built-in. Details in [docs/commands.md](docs/commands.md#templates---from) and the [template format](docs/storage.md#templates).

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
| [`show`](docs/commands.md#show) | `s` | Display an entry with its metadata |
| [`raw`](docs/commands.md#raw--body-only-output) | `r` | Print entry body to stdout |
| [`tag`](docs/commands.md#tag) | `t` | Batch-add or remove tags |
| [`exec`](docs/commands.md#execute-exec--run-a-saved-command) | `x` | Run a saved entry as a shell command |
| [`pick`](docs/commands.md#pick--interactive-launcher-fzf) | `p` | Interactive selector (requires fzf) |

**Git sync**

| Command | Alias | Description |
|---|---|---|
| [`push`](docs/sync.md#push-and-pull) | — | Commit & push the vault (`-n` previews without committing or pushing) |
| [`pull`](docs/sync.md#push-and-pull) | — | Pull `.md` entries and reconcile the cache |
| [`diff`](docs/sync.md#push-and-pull) | — | Local-vs-remote check with action hints (no commit, no push) |

**Index**

| Command | Alias | Description |
|---|---|---|
| [`move`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `m` | Move an entry to a free index |
| [`shift`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `h` | Shift entries up or down by N |
| [`swap`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `w` | Swap the indices of two entries |
| [`compact`](docs/commands.md#reorder-entries-move-swap-shift-compact) | `k` | Reassign indices to 0..n-1 |

**Data**

| Command | Alias | Description |
|---|---|---|
| [`reindex`](docs/storage.md#reindex) | — | Rebuild the cache from the `.md` files |

**Config**

| Command | Alias | Description |
|---|---|---|
| [`config`](docs/commands.md#configuration-config) | `g` | Read/write configuration |
| [`update`](#update) | — | Update koda to the latest version (uv / pipx) |

The single-letter command aliases are reserved and cannot be used as entry shortcuts. Also avoid all-digit shortcuts (a numeric ref is always read as an index) and subcommand names (`koda list` runs the command; `koda r list` still finds the entry).

### Options shared by several commands

| Option | On | Meaning |
|---|---|---|
| `-t` / `--tag` | `add`, `tag` | Tags to set, comma-separated |
| | `list`, `pick`, `remove` | Only entries whose tags contain this text |
| `-T` | `list`, `pick` | Leave out entries whose tags contain this text (`--exclude-tag`) |
| | `tag` | Tags to remove (`--untag`) |
| `-q` / `--query` | `list`, `pick`, `remove` | Only entries whose body, title or description contains this text |
| `-S` / `--shortcuts` | `list`, `pick` | Only entries that have a shortcut |
| `--type` | `list` | Only entries whose frontmatter `type` matches exactly; `--lists` and `--templates` are shorthands for `--type list` and `--type template` |
| `--columns` | `list` | Columns to display: built-in names plus any frontmatter key, or `*` for all frontmatter keys in use (`idx` required) |
| `-V` / `--var` | `raw`, `exec` | Fill `${KEY}` / `$1` placeholders ([details](docs/commands.md#variable-substitution--v----var)) |
| `-n` / `--dry-run` | `exec`, `tag`, `move`, `shift`, `compact`, `push`, `pull` | Show what would happen and change nothing |
| `-f` / `--force` | `remove`, `exec`, `config reset` | Go ahead without the confirmation or safety check |
| `--json` | `list`, `show`, `config` | Machine-readable output ([keys](docs/scripting.md#json-output)) |

Other short flags are per command: `-s` is `--shortcut` on `add` but `--show` on `pick`. `koda <command> -h` lists every option.

To make such an option the default, `koda config set` writes it to `~/.config/koda/config.toml`. List-valued keys take a JSON array and replace the old value in full — e.g. to show every frontmatter key in use:

```bash
koda g set list.columns '["idx", "sc", "tags", "content", "*"]'   # quote it so the shell leaves `*` alone
```

Details in [Configuration](docs/configuration.md).

## Shell completion

Tab completion reads your vault and suggests what you actually store:

```bash
koda --install-completion   # install for the current shell, then restart the shell
koda --show-completion      # print the completion script instead
```

With completion installed:

- `koda <TAB>` completes subcommands and your shortcuts (with their title)
- the entry argument of `show`, `raw`, `exec`, `edit`, `copy`, `list` and `remove` completes shortcuts and indices
- `-t` / `-T` complete existing tags (and, after a comma, the next tag)
- `koda list --type` completes the types in use
- `koda add --from` completes your own templates, then the built-in ones
- `koda config get/set/unset` completes config item names, and `koda config set`
  completes the allowed values of the key you typed (enums, booleans, shell names)

Details in [docs/commands.md](docs/commands.md#version-update-completion).

## Update

koda can update itself — `koda --update` (or `koda update`) detects a uv tool
or pipx install and runs the matching upgrade command. An install made with the
[Installation](#installation) commands follows the latest `main`; an install pinned to a tag stays on
that tag. The commands below are the manual equivalent.

```bash
# uv
uv tool upgrade koda-cli

# pipx
pipx upgrade koda-cli
```

On Windows, koda can't replace its own running `koda.exe`, so `koda update` only prints the upgrade command for your install method; run it yourself.

Installed with plain `pip`? Don't use self-update: it runs `pip install --upgrade koda-cli`, which asks PyPI, and koda is not published there. Run `pip install --upgrade "git+https://github.com/ngt22/koda-cli.git"` instead.

Coming from the older SQLite-based koda? See [Migrating from the SQLite store](docs/storage.md#migrating-from-the-sqlite-store) to import your old SQLite database into the new Markdown vault.

## Uninstall

```bash
# uv
uv tool uninstall koda-cli

# pipx
pipx uninstall koda-cli
```

Data (`~/.local/share/koda/`) and config (`~/.config/koda/`) are not removed by the tool manager. Delete them manually if you want a full cleanup.

## Documentation

| Topic | Page |
|---|---|
| Every command by example, shortcuts, tags, variables, shell aliases | [docs/commands.md](docs/commands.md) |
| For scripts and AI agents: identifiers, `--json` keys, exit codes, running without a terminal | [docs/scripting.md](docs/scripting.md) |
| Markdown entry format, writing entry files by hand, Obsidian, `reindex` | [docs/storage.md](docs/storage.md) |
| `config.toml` keys and environment variables | [docs/configuration.md](docs/configuration.md) |
| Multi-machine sync over Git | [docs/sync.md](docs/sync.md) |
| Threat model and mitigations | [docs/security.md](docs/security.md) |
| Examples by domain (Git, Docker, cloud, ops, LLM) | [EXAMPLES.md](EXAMPLES.md) |
| Neovim plugin: insert an entry from a picker, save a selection, browse the list | [extras/nvim/README.md](extras/nvim/README.md) |

## Development

koda is written in Python with Typer and Rich.

```bash
uv sync                       # editable install of the project + dev tools
uv run pytest                 # run the test suite
uv run ruff check src tests   # lint
uv run ruff format src tests  # auto-format
uv run mypy                   # static type check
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
