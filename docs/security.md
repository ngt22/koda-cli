# Security model

koda runs shell commands and syncs data across machines, so it is worth being
explicit about what it does and does not defend against.

**Threat model.** koda assumes the local user account, its environment and the
local filesystem are trusted. What it treats as untrusted is **entry content
that arrives from outside koda — a Git sync remote, or a `.md` file edited by
another program.** The hardening below targets that boundary. Environment
variables and `config.toml` get the sanity checks listed below, but they are
not a security boundary: whoever controls them can switch the checks off
(`exec.confirm_remote = false`, `KODA_CONFIG_PATH`, `KODA_VAULT_PATH_OVERRIDE`)
or run commands directly (`EDITOR`, `KODA_FZF_OPTS`).

| Area | Risk | Mitigation |
|---|---|---|
| `exec` shell | A mistyped or tampered `exec.shell` could redirect `koda x` to an arbitrary binary | The file name of `exec.shell` must be `sh`, `bash`, `zsh` or `fish`, and it must resolve to an executable. Only the name is checked: a full path to another binary with one of those names is accepted |
| External-edit / sync poisoning | A writable remote (or an edit made outside koda) could rewrite the body of an `exec` entry | An entry whose body no longer matches koda's blessed hash, or that koda has never seen, is marked `source=remote` and **`koda x` prompts before running it** (it refuses when there is no terminal; review with `koda edit` to trust; `exec.confirm_remote=false` opts out, at the cost of the check); `pull --dry-run` previews changes; the `source` flag is local-only and never written to the `.md`. The check covers the body and `koda x` only — [Remote trust boundary](sync.md#remote-trust-boundary) lists what it leaves out |
| uid collision | The old 7-char (28-bit) `uid` was collidable (~16k entries) / preimage-attackable, enabling sync poisoning | New entries get a 16-hex-char (64-bit) `uid`; entries imported by `koda migrate` keep the `uid` they had |
| `vault.path` | A wrong `vault.path` or `KODA_VAULT_PATH` (say `~/.ssh`) would make koda write files and run `git init` there | `vault.path` must resolve to a directory under `$HOME` and outside `~/.ssh`, `~/.gnupg`, `~/.aws`, `~/.config`, `~/.kube`, `~/.docker`, `~/.gcloud` and `~/.azure`. `KODA_VAULT_PATH_OVERRIDE=1` switches the whole check off (meant for CI/tests) |
| File permissions | Other local users reading your data | The cache database is `0600` in a `0700` directory, and `config.toml` is `0600` (directory `0700`) once `koda config set`/`unset` has written it. **Entry files are not restricted:** `entries/*.md`, and a `config.toml` first created by `koda config edit`, get your umask's default (usually `0644`). On a shared machine, run `chmod 700 ~/.local/share/koda` |

**Not in scope.** Entries are stored as **plaintext `.md` files**: do not keep
passwords, tokens, or other secrets in koda, and use a **private** repository
for [Git sync](sync.md). koda also trusts the commands you choose to store and
run; only `exec` entries you trust (or have reviewed).
