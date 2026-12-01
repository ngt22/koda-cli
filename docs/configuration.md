# Configuration

Koda reads `~/.config/koda/config.toml` (XDG: `$XDG_CONFIG_HOME/koda/config.toml`). All settings are optional — unset values fall back to built-in defaults.

```toml
[defaults]
cmd = "raw"       # "raw", "list", "show", or "add" — what bare `koda` does

[list]
per_page = 20     # entries per page
rows = 1          # content preview lines (0 = all)
truncate = 80     # max chars per line (0 = no truncation)
sort_by = "idx"   # default sort column
desc = false      # sort direction
columns = ["idx", "sc", "tags", "content"]   # idx is required; available: idx, uid, sc, tags, title, content, created_at
display = "title" # content column mode: title | body | full | both

[vault]
path = "~/.koda-cli"   # directory holding entries/*.md and the .koda/ cache; open this in Obsidian

[exec]
shell = "sh"      # shell used by exec — restricted to: sh, bash, zsh, fish
```

Priority order: **CLI flags > environment variables > config file > built-in defaults**

> **Security**: `exec.shell` is restricted to an allowlist (`sh`, `bash`, `zsh`, `fish`) that must resolve to an installed executable. This prevents a tampered config from redirecting `koda x` to an arbitrary binary. The config file (`config.toml`) and the cache database are created with `0600` permissions and their parent directories with `0700`. The `vault.path` must resolve to a directory under `$HOME` (set `KODA_VAULT_PATH_OVERRIDE=1` to allow another location for CI/tests).

## Environment variables

| Variable | Purpose |
|---|---|
| `KODA_VAULT_PATH` | Override the vault directory (overrides `vault.path` in config) |
| `KODA_DEFAULT_CMD` | Override `defaults.cmd` for this session |
| `KODA_CONFIG_PATH` | Override config file path |
| `KODA_VAULT_PATH_OVERRIDE` | Set to `1` to allow a vault outside `$HOME` (CI/tests). The old name `KODA_DB_PATH_OVERRIDE` still works |
| `KODA_FZF_OPTS`         | Extra flags passed to `fzf` by `pick` (e.g. `--height 40% --layout reverse`) |
| `EDITOR`                | Editor for `add`, `edit`, and `config edit` (default: `vim`) |
