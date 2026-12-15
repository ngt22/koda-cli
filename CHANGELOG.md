# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.8.6] - 2026-12-16

### Fixed
- `koda exec` on Windows now passes the memo body to the shell as a single
  argument. `os.execvp` does not quote arguments on Windows, so
  `sh -c "ssh -N -L ... dt"` reached the shell as `sh -c ssh -N -L ... dt` and
  only `ssh` ran. On Windows the command now runs via `subprocess` and koda
  exits with its return code (130 on Ctrl-C); other platforms still use
  `os.execvp` (#198).
- `koda update` (and `koda --update`) on Windows no longer leaves the old
  `koda.exe` in place. The running executable is locked, so uv, pipx and pip
  upgraded the package but failed to overwrite the entry point ("os error 32").
  On Windows koda now prints the detected install method and the exact upgrade
  command to run yourself, and exits with code 0; other platforms still run the
  upgrade (#199).

## [0.8.5] - 2026-12-14

### Changed
- **Behavior change:** the built-in `todo` template now saves one todo per
  entry (`type: todo`, titled with the item, optional `due` prop) instead of a
  single checklist entry (`type: list`). Mark a todo done with `koda tag <ref>
  done` and list open ones with `koda l -t todo -T done`. Existing checklist
  entries keep working; add several todos in one go with a shell loop, e.g.
  `while read x; do koda add --from todo -V "item=$x"; done`.

### Fixed
- `koda config` and config-value shell completion no longer fail with
  `ModuleNotFoundError: No module named 'click'`: `completion` now imports
  `Context` from the click vendored by typer (`typer._click`, typer >= 0.26),
  falling back to the standalone `click` package.

### Added
- Documented how to set list-valued config keys (`list.columns`) with
  `koda config set`: the `config set` help, README, and configuration docs now
  show the JSON-array syntax, including the `*` sentinel.

## [0.8.4] - 2026-12-14

### Added
- Tab completion now suggests config item names for `koda config get/set/unset`,
  and the allowed values (enums, booleans, shell names) for the value argument
  of `koda config set`.

### Fixed
- The config path is now resolved when the config is loaded, not at import
  time, so a `KODA_CONFIG_PATH` set after `koda.config` is imported is
  honored.

## [0.8.3] - 2026-12-13

### Added
- The `*` sentinel in `koda list --columns` (and `list.columns` in the config)
  expands, in place, to every frontmatter key present on the matched entries —
  so a type's own keys (e.g. `author`, `rating`) show up without enumerating
  them, and unknown keys are picked up automatically. With a `--type` filter the
  `type` key itself is omitted; without one it is kept.
- `templates.empty_props` in the config keeps props listed in a template's
  `output.props` even when the answer is empty (`key: ''`), so the slot exists
  for `koda edit` later. Off by default.

## [0.8.2] - 2026-12-13

### Added
- `koda list --columns` (and `list.columns` in the config) accepts frontmatter
  keys koda does not manage — e.g. `author`, `rating` — as columns. Built-in
  names win on collision; entries without the key show `-`.

## [0.8.1] - 2026-12-13

### Docs
- The README has a Templates section: `koda add --from` examples, the 18
  built-in templates, and how a custom template overrides a built-in.
- The shared-options table lists `koda list --type` and its `--lists` /
  `--templates` shorthands.

## [0.8.0] - 2026-12-13

### Added
- `koda show` and `--json` (`props`) include frontmatter keys koda does not
  manage, such as `type` and your own Obsidian properties. `koda show` also
  prints the description.
- `koda list --type <type>` filters by the frontmatter `type` (exact match),
  with `--lists` and `--templates` as shorthands for `--type list` and
  `--type template`. Works with `--json` too.
- Templates: `koda add --from <template>` asks each field (or takes
  `-V KEY=VALUE`) and saves the filled-in text as a new entry with the
  template's title, shortcut, tags, `type` and frontmatter properties. `-n`
  previews it. A template is an entry with `type: template` (`fields`,
  `output`, a `${key}` body).
- 18 built-in templates: todo, ssh-host, systemd-unit, compose-service, cron,
  issue, pr, commit, prompt, daily, meeting, journal, workout, travel, recipe,
  song, movie, book. `koda list --templates` lists them after your own, and
  `koda edit <name>` copies one into the vault to customize it.
- Tab completion (`koda --install-completion`) now suggests shortcuts with
  their title, tags for `-t`/`-T`, types for `koda list --type`, and
  templates (yours and built-in) for `koda add --from`, read from your vault.

### Changed
- `koda push` and `koda pull` track `<remote>/<branch>` when the vault has no
  upstream yet (a vault set up with `git remote add`), and a vault with no
  commits checks it out. `koda pull` errors, listing the remote's branches,
  when the remote has no branch of that name. It used to print
  `Pull complete.` without pulling anything.
- `koda exec` refuses to run a `type: template` entry.
- The cache schema is now version 2 (a `props` column). An existing cache is
  rebuilt on the next command, so every entry comes back unreviewed
  (`source=remote`) once; review with `koda edit` before `koda x` runs it.

### Removed
- Backward-compatibility code: `koda migrate` (legacy SQLite `koda.db`
  import), the `/koda.db` line `koda push` added to `.gitignore`, and the
  `~/.koda-cli` vault fallback. Move an old `~/.koda-cli` to
  `~/.local/share/koda` or set `vault.path`.

## [0.7.0] - 2026-12-12

### Added
- `defaults.cmd = "exec"`: `koda <ref> [args…]` runs the entry like `koda x`,
  and `koda pick` without an action flag executes the selection. Bare `koda`
  still only prints the latest body.

### Changed
- The default vault follows the XDG Base Directory spec:
  `$XDG_DATA_HOME/koda` (`~/.local/share/koda` when unset) instead of
  `~/.koda-cli`, so koda no longer adds a dot-directory to `$HOME`. An existing
  `~/.koda-cli` keeps being used; move it or set `vault.path` to switch.
  `vault.path` / `KODA_VAULT_PATH` still override the default.
- The default vault is accepted even when `XDG_DATA_HOME` points outside
  `$HOME`.
- When the vault is the folder holding the legacy `koda.db`, `koda push` adds
  `/koda.db` to `.gitignore` so the old database is never synced.

## [0.6.0] - 2026-12-03

### Changed (breaking)
- Entries are now stored as plain Markdown files, one
  `~/.koda-cli/entries/<slug>.md` per entry (YAML frontmatter + body), instead
  of a SQLite database. SQLite remains only as a local cache under
  `~/.koda-cli/.koda/`. Run `koda migrate` once to import an existing
  `~/.local/share/koda/koda.db`; `koda reindex` rebuilds the cache.
- Git sync is plain `git` on the vault. The JSONL payload, the `git.*`
  settings, `koda export` / `koda import` / `koda backup` and the Turso backend
  (`db.backend`, `turso.*`) are gone; `db.path` / `KODA_DB_PATH` are replaced
  by `vault.path` / `KODA_VAULT_PATH`.
- `koda edit` opens the entry's `.md` file itself (frontmatter and body)
  instead of a temporary buffer with a metadata footer.
- Duplicate display indices are fixed automatically instead of pausing sync:
  the entry created first keeps the idx and the other moves past the current
  maximum (ties by uid), so every machine converges on the same numbers.
  `koda push`/`koda pull` commit the move. `koda resolve`, `.koda/conflicts.json`
  and exit code 5 are removed. `koda pull` now rebases with `--autostash`.
- `--json` output no longer includes `id` (an internal cache row number that
  differed between machines and changed on cache rebuild); `--sort-by id` is
  gone. Use `uid` as the stable identifier.
- `KODA_DB_PATH_OVERRIDE` is renamed `KODA_VAULT_PATH_OVERRIDE`; the old name
  is still honored.

### Added
- `koda --update` / `koda update` self-update: detects the install method
  (uv tool, pipx, or pip) and runs the matching upgrade command.
- `koda push --dry-run` (`-n`): previews what a push would commit and push
  (new / updated / deleted entries, plus ahead/behind vs the remote) without
  writing anything — no commit, no push, no `pull --rebase`.
- `koda diff`: read-only pre-sync check showing local vs remote changes with
  action hints (`koda push` / `koda pull`); prints "In sync with the remote."
  when there is nothing to do.

### Changed
- Internal cleanup: removed SQLite-era dead code (unused constants, the old
  editor-footer parser) and consolidated duplicated logic (sort validation,
  entry deletion, exec argv/remote-confirmation, fzf invocation, git change
  listing, config key checks).
- `koda remove` and `koda pick --show` now print the same entry header as
  `koda show` (including `modified` and the `source: remote` flag).
- `--sort-by` help lists every valid column; git hints show the actual vault
  path instead of `~/.koda-cli`.

### Documentation
- README rewritten as overview, install, quick start and quick reference
  (1,027 → ~200 lines). Installation and a quick start that runs on an empty
  vault come first, one table says what koda does, and the options table lists
  the options shared by several commands. Details moved to `docs/commands.md`,
  `docs/scripting.md`, `docs/storage.md`, `docs/configuration.md`,
  `docs/sync.md` and `docs/security.md`.
- New `docs/scripting.md` for scripts and AI agents: which identifier to rely
  on (uid, shortcut or index), `--json` keys, creating entries, exit codes and
  behaviour without a terminal.
- `docs/commands.md` lists the commands first, then the topics that span
  several commands (shortcuts, tags, variables). The docs say "shortcut" and
  "index" for entries throughout, explain what `source=remote` means, and link
  the Neovim plugin.
- Install instructions no longer pin the nonexistent `v0.5.0` tag.
- Removed leftovers from the pre-Markdown sync design (JSONL payload,
  "deletions are not synced").
- Corrected the docs against the current behaviour: sync setup order and the
  first-push, conflict and second-machine caveats; what the `source=remote`
  check covers; how to write an entry file by hand; one `-V` per named value;
  shortcut rules; the security notes (`exec.shell`, `vault.path`, file
  permissions); and install/update wording (no release tag to pin yet, the
  `pip` self-update path). Examples no longer reuse a shortcut or depend on a
  particular index.
- `SECURITY.md`, `CONTRIBUTING.md` and the Neovim README no longer describe
  the removed JSONL/Turso design; `assets/make-demo.py` records the demo in a
  throwaway vault instead of the real one.

### Fixed
- `koda tag` and `koda copy` no longer mark an unreviewed `source=remote`
  entry as trusted. Tagging preserves the entry's trust state, and a copy of a
  remote entry stays `source=remote`, so `koda x` still prompts before running it.
- `koda migrate` now skips legacy rows whose uid already exists in the vault
  instead of writing a duplicate `.md` file. Skipped rows are recorded as a
  koda entry (tag: `migrate`) and listed in the command output — nothing is
  overwritten or deleted.
- `reconcile`: when two `entries/*.md` files share a uid, the cache now
  deterministically reflects the last file (filename order) on every run
  instead of flip-flopping between the two (mtime-gate skip no longer
  overrides a same-scan duplicate).
- `koda pick -x` no longer crashes with `TypeError: 'OptionInfo' object is not
  iterable` after an entry is selected (broken since #138 added trailing
  arguments to `exec`), and `koda pick -e` prints the `Entry [n] updated.`
  confirmation again.

## [0.4.0] - 2026-08-10

### Added
- Python 3.13 support: the CI matrix, classifiers, and badge now include 3.13.

### Changed
- `koda raw` now prints the stored body byte-for-byte. The previous automatic
  transforms — stripping shell-style inline comments and appending a trailing
  newline when missing — are removed. **Breaking:** consumers that relied on
  the old shell-safe output must handle comments and newlines themselves.

### Docs
- README overhaul: fixed example errors (group shortcut, progress line),
  documented sync deletion/conflict caveats and uid collision, documented CSV
  escaping for `-V`, merged the standalone Options section into the Command
  reference, removed the eval example, added Uninstall and
  `KODA_DB_PATH_OVERRIDE` docs, and clarified the `exec.shell` threat model.

## [0.3.0] - 2026-06-12

### Added
- `koda exec <ref> [args…]` now forwards trailing CLI arguments to the command.
  They become the shell's real positional parameters (`$1`, `$2`, `"$@"`); if the
  body doesn't reference them they are appended at the end (like a shell alias),
  so `koda x dcu llama-server` runs `docker compose up -d llama-server` while
  `koda x dcu` runs the bare command — no `$1`/`${}` placeholder required.
  Bodies can also use `${1:-default}` for fallbacks. Use `--` before option-like
  args. (`-V` textual substitution is unchanged.)
- `koda exec --dry-run` / `-n` prints the resolved command (variables already
  substituted) without executing it, skipping the remote-confirmation prompt and
  shell validation — a safe way to preview an unreviewed `source=remote` entry.
- `SECURITY.md` (vulnerability reporting policy) and `CODE_OF_CONDUCT.md`
  (Contributor Covenant) for the project.
- CI now runs `mypy` static type checking, and `pytest` enforces a 60% coverage
  floor (`--cov-fail-under`).
- `--json` output for `list`, `show`, and `config` for scripting (jq-friendly).
- `koda list <idx|shortcut>` is now shorthand for `koda show <idx|shortcut>`
  instead of erroring on an unexpected argument.
- `--dry-run` on `compact`, `shift`, `move`, and `tag` previews changes
  without modifying the database.
- `--quiet` on `add`, `copy`, `tag`, `move`, and `swap` suppresses the
  success message; `add --print-uid` / `add --print-idx` print the new
  entry's uid / idx to stdout for pipelines.
- `koda export [--out PATH]` writes all entries as JSON Lines to stdout or a
  file, and `koda import <file>` merges a JSONL file into the local database.
- `koda diff [--file PATH]` shows a uid-level diff (local-only / remote-only /
  changed) between the local database and the remote payload.
- `koda backup --out PATH` writes a consistent single-file SQLite snapshot
  (`VACUUM INTO`).
- `koda pick --multi/-m` for fzf multi-select: prints selected IDXs (pipe to
  `remove`/`tag`) or applies `--raw`/`--show` per selection. Extra fzf flags
  via the `KODA_FZF_OPTS` environment variable.
- `koda config show` as an explicit subcommand, equivalent to bare
  `koda config`.

### Changed
- `-q` is now exclusively the short flag for `--query` (substring search) on
  `list`, `remove`, and `pick`. The `--quiet` flag on `add`/`copy`/`tag`/`move`/
  `swap` no longer has a `-q` short alias — spell out `--quiet`. This removes the
  ambiguity of `-q` meaning different things on different commands.
- `koda --help` now groups commands into labeled sections (Core, Git sync, Data,
  Index, Config) instead of one flat list, making the `push`/`pull` sync
  commands and the data/index commands easier to discover. The README subcommand
  quick reference is grouped to match.

### Fixed
- `swap` no longer fails with a UNIQUE-constraint error when one of the entries
  sits at display index `-1` (the temporary index is now derived from the table
  rather than a hardcoded `-1` sentinel).

## [0.2.0] - 2026-06-06

### Added
- Git sync over JSON Lines: `push` / `pull` commands plus `git.*` configuration,
  merging by `uid` + `modified_at`.
- `list.columns` configuration to toggle which columns `koda list` shows.
- Developer infrastructure: ruff (lint + format), a GitHub Actions CI matrix on
  Python 3.10/3.11/3.12, pre-commit hooks, and a `PRAGMA user_version` migration
  framework.
- `CONTRIBUTING.md`, GitHub issue/PR templates, and an MIT `LICENSE` file.

### Changed
- Split the `main.py` monolith into a `koda/commands/` package plus a shared
  `koda/runtime.py`; `main.py` is now thin wiring.
- Config and database are now resolved lazily, so importing the CLI has no side
  effects.
- Consolidated `get_memos` / `get_memos_all` into a single method and
  straightened `MemoMerger.merge`'s insert path.

### Fixed
- `raw` output is now newline-terminated for POSIX tool interop.
- `add` exits non-zero on empty-content abort and prioritizes text arguments
  over piped stdin.
- Error output now goes to stderr instead of stdout.
- `exec` runs multi-line bodies in a single shell.
- `tag` reports accurate add/remove counts in its completion message.

### Security
- Restricted `exec.shell` to an allowlisted, absolute-path executable.
- Hardened on-disk permissions for the config file and database.

## [0.1.1] - 2026-04-24

### Fixed
- Convert query parameters to tuples for Turso libsql compatibility.

## [0.1.0] - 2026-04-24

### Added
- Turso remote database backend.
- Neovim integration.

### Fixed
- Use CSV (comma + quotes) as the positional-variable delimiter and stop
  escaping positional values with `re.escape()`.

## [0.0.2] - 2026-04-22

### Added
- Interactive `pick` command backed by fzf.

## [0.0.1] - 2026-04-22

### Fixed
- Expand `~` in the database path from config.
- Use the correct package name for version lookup.

## [0.0.0] - 2026-04-22

### Added
- Initial public release: SQLite-backed memo store with `add`, `list`, `show`,
  `raw`, `edit`, `remove`, `copy`, `tag`, `exec`, index management
  (`move` / `swap` / `shift` / `compact`), shortcuts, tags, variable
  substitution, and a `config` subcommand.

[Unreleased]: https://github.com/ngt22/koda-cli/compare/v0.8.6...HEAD
[0.8.6]: https://github.com/ngt22/koda-cli/compare/v0.8.5...v0.8.6
[0.8.5]: https://github.com/ngt22/koda-cli/compare/v0.8.4...v0.8.5
[0.8.4]: https://github.com/ngt22/koda-cli/compare/v0.8.3...v0.8.4
[0.8.3]: https://github.com/ngt22/koda-cli/compare/v0.8.2...v0.8.3
[0.8.2]: https://github.com/ngt22/koda-cli/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/ngt22/koda-cli/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/ngt22/koda-cli/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/ngt22/koda-cli/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/ngt22/koda-cli/compare/v0.4.0...v0.6.0
[0.4.0]: https://github.com/ngt22/koda-cli/releases/tag/v0.4.0
