# Security model

koda runs shell commands and syncs data across machines, so it is worth being
explicit about what it does and does not defend against.

**Threat model.** koda assumes the local user account and the local filesystem
are trusted, and that **anything reaching an entry from outside — a Git sync
remote, an externally edited `.md` file, the `KODA_*` environment variables, a
hand-edited `config.toml` — is not.** The hardening below targets that boundary.

| Area | Risk | Mitigation |
|---|---|---|
| `exec` shell | A tampered `exec.shell` could redirect `koda x` to an arbitrary binary | `exec.shell` is restricted to an allowlist (`sh`, `bash`, `zsh`, `fish`) that must resolve to an absolute executable |
| External-edit / sync poisoning | A writable remote (or an edit made outside koda) could rewrite the body of an `exec` entry | An entry whose body no longer matches koda's blessed hash is marked `source=remote` and **`koda x` prompts before running it** (review with `koda edit` to trust; `exec.confirm_remote=false` opts out, at the cost of the check); `pull --dry-run` previews changes; the `source` flag is local-only and never written to the `.md`. See [Remote trust boundary](sync.md#remote-trust-boundary) |
| uid collision | The old 7-char (28-bit) `uid` was collidable (~16k entries) / preimage-attackable, enabling sync poisoning | `uid` is 16 hex chars (64-bit); legacy short uids still resolve via prefix match |
| `vault.path` | `KODA_VAULT_PATH=~/.ssh` could point koda's file writes at an attacker-chosen location | `vault.path` must resolve to a directory under `$HOME`; `KODA_VAULT_PATH_OVERRIDE=1` is the explicit escape hatch for CI/tests |
| File permissions | World-readable secrets on disk | `config.toml` and the cache database are written `0600`, their parent dirs `0700` |

**Not in scope.** Entries are stored as **plaintext `.md` files** — see the
repeated note above: do not keep passwords, tokens, or other secrets in koda, and
use a **private** repository for Git sync. koda also trusts the commands you
choose to store and run; only `exec` entries you trust (or have reviewed).
