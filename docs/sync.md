# Git sync

The vault (`~/.koda-cli`) is **itself a git repository**, and the `entries/*.md` files are the synced artifact — so sync is just plain `git` on files, readable and editable straight from GitHub. There is no bespoke merge format:

```bash
koda push       # git add/commit the entries, then push to the remote
koda push -n    # preview what a push would commit and push — writes nothing
koda pull       # git pull --rebase, then reconcile the cache from the .md files
koda diff       # read-only pre-sync check: local vs remote changes with action hints
```

`koda diff` and `koda push -n` are strictly read-only: they only `git fetch`
and compare, and never modify the vault, commit, or push.

> **Deletions sync.** `koda remove` deletes the `.md`; `koda push` commits the
> deletion and other machines drop the entry on their next `koda pull`.

`push` commits `entries/*.md`, runs `git pull --rebase` (when an upstream exists) so the branch stays linear, then pushes. `pull` rebases the latest commits in and reconciles the cache. The `.koda/` cache directory is **git-ignored automatically** — koda adds it to `.gitignore` on first push, so the disposable cache never ends up in the repo.

Concurrent edits to the *same* entry surface as an **ordinary git file conflict** on that one `.md` — resolve it with your usual git workflow, then run any `koda` command to reconcile.

When two machines each add an entry that lands on the same display index, koda fixes it automatically: the entry created first keeps the index and the other moves to the next index after the current maximum (ties break by uid). The rule is deterministic, so every machine makes the same move. `koda push`/`koda pull` commit the move and report it (`idx 32 was shared — moved 'deploy' to 45.`); sync never pauses for it.

> **Security note**: entries are stored as **plaintext `.md` files** committed to the repo.
> Any passwords, tokens, or secrets stored in koda will be committed to the sync
> repository in plaintext. Use a **private** repository and avoid storing sensitive
> values in koda when Git sync is enabled.

### Setup

koda initialises the vault as a git repo on first `push`; you only need to add a remote once.

```bash
# 1. Create a repo on GitHub (private recommended), then add it as the remote:
git -C ~/.koda-cli remote add origin git@github.com:YOUR_USERNAME/koda-vault.git

# 2. Push — koda commits entries/*.md and sets the upstream on the first push:
koda push
```

If no remote is configured, `koda push` commits locally and tells you how to add one.

### Push and pull

```bash
koda push          # commit entries/*.md and push
koda pull          # pull and reconcile
koda pull --dry-run   # (or -n) show incoming changes without applying them
```

koda resolves the remote automatically: it uses the current branch's upstream when set, otherwise it runs `git push -u <remote> <branch>` on the first push to create one (`origin` if present, else the first listed remote).

Each entry is its own file, so concurrent edits to *different* entries merge
cleanly. If the **same** entry is edited on two machines before either pushes,
`git pull --rebase` stops on that file and koda prints the vault path with the
`git rebase --continue` / `--abort` commands to finish by hand. `koda pull`
stashes uncommitted local edits around the rebase (`--autostash`).

### Remote trust boundary

The sync remote is **outside your trust boundary**. Anyone who can write to it (a compromised account, a shared repo, a malicious collaborator) can change the body of any synced entry — including one bound to a shortcut you `exec`. koda contains this with the same trust model it uses for any external edit:

- **Entries changed by a `pull` are detected as external edits and marked `source=remote`.** `koda exec`/`koda x` **prompts for confirmation before running a `source=remote` entry**, so a silently rewritten `deploy` snippet cannot execute unattended. The recommended way to trust an entry is to **review it with `koda edit <ref>`**, which clears the flag back to `local` permanently. `koda x -f/--force` runs it once without prompting — prefer `edit` over habitually reaching for `-f`, since an `-f` baked into an alias or script silently disables the check. A [group entry](commands.md#execute-exec--run-a-saved-command) gates the same way: if the group or any expanded child is `source=remote`, `koda x` prompts once before running the whole group.
- **Preview before you merge.** `koda pull --dry-run` fetches and shows the incoming file changes *without* applying them, so you can inspect them first.
- **Trust state is local-only.** The `source` flag lives in the cache and is **never written into the `.md` files**, so a remote cannot label its own entries `local` to dodge the prompt.

```bash
koda pull --dry-run     # (or -n) show what would change, write nothing
koda pull               # pull + reconcile; externally changed entries become source=remote
koda x deploy           # prompts because 'deploy' was changed on the remote
koda edit deploy        # review it → trusted (source=local), no more prompts
koda x deploy -f        # run once without prompting (does NOT clear the flag)
```

> **Disabling the prompt** — if you fully trust your sync remote, set
> `exec.confirm_remote = false` (or `koda config set exec.confirm_remote false`)
> to turn the confirmation off. **This is a security downgrade**: a compromised
> remote could then run arbitrary code via `koda x` with no confirmation. Leave
> it `true` (the default) unless you control the remote end to end.

### Setting up a second machine

The vault is a git repo, so just clone it to the default vault path and koda picks it up:

```bash
# On the new machine: clone the vault repo to ~/.koda-cli
git clone git@github.com:YOUR_USERNAME/koda-vault.git ~/.koda-cli

# Build the cache from the .md files (or just run any koda command)
koda reindex
koda list
```

To keep both machines in sync afterwards, `koda pull` before you start and `koda push` when you finish.
