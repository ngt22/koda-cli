# Git sync

The vault (`~/.local/share/koda`) is **itself a git repository**, and the `entries/*.md` files are the synced artifact — so sync is just plain `git` on files, readable and editable straight from GitHub. There is no bespoke merge format:

```bash
koda push       # commit every change in the vault, then push to the remote
koda push -n    # preview what a push would commit and push — no commit, no push
koda pull       # git pull --rebase, then reconcile the cache from the .md files
koda diff       # pre-sync check: local vs remote changes with action hints
```

`koda diff` and `koda push -n` never commit or push: they `git fetch` and
compare. Like every koda command, they first reconcile the cache with the
files, which fills in missing machine keys (`uid`, `idx`, `created`,
`updated`) on entries written by hand.

> **Deletions sync.** `koda remove` deletes the `.md`; `koda push` commits the
> deletion and other machines drop the entry on their next `koda pull`.

`push` commits **every change in the vault folder** (`git add -A`) — the entries, plus any other file you keep under `~/.local/share/koda` — runs `git pull --rebase` (when the remote has the branch) so the branch stays linear, then pushes. `pull` rebases the latest commits in and reconciles the cache. Two directories are **git-ignored automatically** (koda adds them to `.gitignore` when you push): `.koda/`, the local cache and review state, and `.obsidian/`, Obsidian's per-machine settings. Neither ends up in the repo, so Obsidian settings and plugins do not sync.

Concurrent edits to the *same* entry surface as an **ordinary git file conflict** on that one `.md` — resolve it with your usual git workflow, then run any `koda` command to reconcile.

When two machines each add an entry that lands on the same index, koda fixes it automatically: the entry created first keeps the index and the other moves to the next index after the current maximum (ties break by uid). The rule is deterministic, so every machine makes the same move. `koda push`/`koda pull` commit the move and report it (`idx 32 was shared — moved 'deploy' to 45.`); sync never pauses for it.

> **Security note**: entries are stored as **plaintext `.md` files** committed to the repo.
> Any passwords, tokens, or secrets stored in koda will be committed to the sync
> repository in plaintext. Use a **private** repository and avoid storing sensitive
> values in koda when Git sync is enabled.

## Setup

koda turns the vault into a git repo on the first `koda push`, so run that once before adding the remote.

```bash
# 1. Initialise the vault repo and commit locally (koda reports that no remote is set):
koda push

# 2. Create an EMPTY private repo on GitHub (no README, .gitignore or license),
#    then add it as the remote:
git -C ~/.local/share/koda remote add origin git@github.com:YOUR_USERNAME/koda-vault.git

# 3. Push again — koda sets the upstream on this first push to the remote:
koda push
```

If the remote branch already has commits (for example a README created on GitHub, or a vault pushed from another machine), `koda push` and `koda pull` track it and rebase onto it before pushing. If you add a remote to a vault that has never been pushed, `koda pull` checks out the remote branch.

## Push and pull

```bash
koda push          # commit the vault and push
koda pull          # pull and reconcile
koda pull --dry-run   # (or -n) list incoming file changes without applying them
```

koda resolves the remote automatically: it uses the current branch's upstream when set. Otherwise it fetches and tracks `<remote>/<branch>` (same branch name) if the remote has it (`Tracking origin/main.`), or, on `koda push`, runs `git push -u <remote> <branch>` to create it. `koda pull` stops with an error listing the remote's branches when the remote has no branch of that name. Switch branches (for example `git -C ~/.local/share/koda branch -m master main`) or set one with `git branch -u`. `<remote>` is the first name `git remote` lists (alphabetical order), so with several remotes it is not necessarily `origin`.

Each entry is its own file, so concurrent edits to *different* entries merge
cleanly. If the **same** entry is edited on two machines before either pushes
— or both machines create an entry that gets the same file name, such as the
same title — `git pull --rebase` stops on that file and koda prints the vault
path with the `git rebase --continue` / `--abort` commands to finish by hand.
**Finish the rebase with git before running `koda push` again:** a `koda push`
during a stopped rebase commits the file with the conflict markers still in it.

`koda pull` stashes uncommitted local edits around the rebase (`--autostash`).
If a stashed edit conflicts with what was pulled, koda still prints
`Pull complete.`, but that file is left with conflict markers
(`<<<<<<< Updated upstream`) and your edit stays in `git stash`. Fix the file
by hand, `koda push`, then `git -C ~/.local/share/koda stash drop`.

## Remote trust boundary

The sync remote is **outside your trust boundary**. Anyone who can write to it (a compromised account, a shared repo, a malicious collaborator) can change the body of any synced entry — including one bound to a shortcut you `exec`. koda contains this with the same trust model it uses for any external edit:

- **Entries added or changed by a `pull` are detected as external edits and marked `source=remote`.** `koda exec`/`koda x` **prompts for confirmation before running a `source=remote` entry** (and refuses outright when there is no terminal to prompt on), so a silently rewritten `deploy` entry cannot execute unattended. The recommended way to trust an entry is to **review it with `koda edit <ref>`**, which clears the flag back to `local` until the body is changed outside koda again. `koda x -f/--force` runs it once without prompting — prefer `edit` over habitually reaching for `-f`, since an `-f` baked into an alias or script silently disables the check. A [group entry](commands.md#execute-exec--run-a-saved-command) gates the same way: if the group or any expanded child is `source=remote`, `koda x` prompts once before running the whole group.
- **Preview before you merge.** `koda pull --dry-run` fetches and lists the incoming file changes (a `git diff --stat`: file names and line counts) *without* applying them. To read the changed text itself, follow it with `git -C ~/.local/share/koda diff HEAD '@{u}'`.
- **Trust state is local-only.** The `source` flag lives in the cache and is **never written into the `.md` files**, so a remote cannot label its own entries `local` to dodge the prompt.
- **What the check does not cover.** It compares the entry *body* and gates `koda x` only. `koda raw` prints a changed body without asking, so a `$(koda r <ref>)` inside another command is not protected. A remote can also move a shortcut or index from one entry to another without touching either body; if both entries are already trusted, `koda x <shortcut>` then runs the other entry with no prompt. Preview pulls from any remote you do not fully control.

```bash
koda pull --dry-run     # (or -n) list incoming file changes, apply nothing
koda pull               # pull + reconcile; new and changed entries become source=remote
koda x deploy           # prompts because 'deploy' was changed on the remote
koda edit deploy        # review it → trusted (source=local), no more prompts
koda x deploy -f        # run once without prompting (does NOT clear the flag)
```

> **Disabling the prompt** — if you fully trust your sync remote, set
> `exec.confirm_remote = false` (or `koda config set exec.confirm_remote false`)
> to turn the confirmation off. **This is a security downgrade**: a compromised
> remote could then run arbitrary code via `koda x` with no confirmation. Leave
> it `true` (the default) unless you control the remote end to end.

## Setting up a second machine

The vault is a git repo, so clone it to the default vault path and koda picks it up. Clone **before running any koda command** on the new machine: koda creates `~/.local/share/koda` (`$XDG_DATA_HOME/koda`) on first run, and `git clone` refuses a directory that already exists and is not empty (move it away first if it does).

```bash
# On the new machine: clone the vault repo to ~/.local/share/koda
# (or to the path in vault.path, if you set one)
git clone git@github.com:YOUR_USERNAME/koda-vault.git ~/.local/share/koda

# Build the cache from the .md files (or just run any koda command)
koda reindex
koda list
```

Every entry starts **unreviewed** (`source=remote`) on the new machine, because review state is kept per machine and never synced. `koda x <ref>` asks before running each entry until you review it with `koda edit <ref>`; `koda x <ref> -n` shows what would run. To turn the prompt off for a repository you fully control, see the note in [Remote trust boundary](#remote-trust-boundary).

To keep both machines in sync afterwards, `koda pull` before you start and `koda push` when you finish.
