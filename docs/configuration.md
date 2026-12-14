# Configuration

Koda reads `~/.config/koda/config.toml` (XDG: `$XDG_CONFIG_HOME/koda/config.toml`). All settings are optional — unset values fall back to built-in defaults.

```toml
[defaults]
cmd = "raw"       # "raw", "list", "show", "add", or "exec" — what `koda` / `koda <ref>` without a subcommand does

[list]
per_page = 20     # entries per page
rows = 1          # content preview lines (0 = all)
truncate = 80     # max chars per line (0 = no truncation)
sort_by = "idx"   # default sort column
desc = false      # sort direction
columns = ["idx", "sc", "tags", "content"]   # idx is required; built-ins: idx, uid, sc, tags, title, content, created_at; any frontmatter key may be used, and "*" expands in place to all frontmatter keys in use
display = "title" # content column mode: title | body | full | both

[vault]
path = "~/.local/share/koda"   # $XDG_DATA_HOME/koda. Holds entries/*.md and the .koda/ cache; open this in Obsidian

[templates]
empty_props = false   # keep props listed in a template's `output.props` even when the answer is empty (`key: ''`), so the slot can be filled in later

[exec]
shell = "sh"      # shell used by exec — restricted to: sh, bash, zsh, fish
confirm_remote = true   # ask before `koda x` runs an unreviewed (source=remote) entry
```

Priority order: **CLI flags > environment variables > config file > built-in defaults**

`koda config set` (alias `koda g set`) writes these keys from the command line. List-valued keys take a JSON array and replace the old value in full:

```bash
koda g set list.columns '["idx", "sc", "tags", "content", "*"]'   # quote it so the shell leaves `*` alone
```

With `defaults.cmd = "exec"`, `koda <ref> [args…]` runs the entry like `koda x <ref> [args…]` (`-n`, `-V`, `-f` and `--` work the same, and unreviewed remote entries still prompt). Bare `koda` never executes: it prints the latest entry's body as with `raw`. A ref that matches no entry is an error, so a mistyped subcommand such as `koda lsit` runs nothing — unless it happens to match a shortcut. `koda pick` without an action flag executes the selection.

> **Security**: the file name of `exec.shell` must be one of `sh`, `bash`, `zsh`, `fish`, and it must resolve to an installed executable. This catches typos and arbitrary binary names; a full path to a different binary with one of those names still passes. `vault.path` must be the default vault or resolve to a directory under `$HOME` and outside `~/.ssh`, `~/.gnupg`, `~/.aws`, `~/.config`, `~/.kube`, `~/.docker`, `~/.gcloud` and `~/.azure` (`KODA_VAULT_PATH_OVERRIDE=1` switches that check off, for CI/tests). `koda config set`/`unset` write `config.toml` as `0600` in a `0700` directory; a file first created by `koda config edit` keeps your umask's default. Setting `exec.confirm_remote = false` removes the confirmation before unreviewed entries run — read [Remote trust boundary](sync.md#remote-trust-boundary) first. The full picture is in [Security model](security.md).

## Environment variables

| Variable | Purpose |
|---|---|
| `KODA_VAULT_PATH` | Override the vault directory (overrides `vault.path` in config) |
| `KODA_DEFAULT_CMD` | Override `defaults.cmd` for this session |
| `KODA_CONFIG_PATH` | Override config file path |
| `KODA_VAULT_PATH_OVERRIDE` | Set to `1` to skip the `vault.path` location check, so a vault outside `$HOME` — or inside a protected directory such as `~/.ssh` — is accepted (CI/tests). Any non-empty value counts, even `0`. The old name `KODA_DB_PATH_OVERRIDE` still works |
| `KODA_FZF_OPTS`         | Extra flags passed to `fzf` by `pick` (e.g. `--height 40% --layout reverse`) |
| `EDITOR`                | Editor for `add`, `edit`, and `config edit` (default: `vim`) |
