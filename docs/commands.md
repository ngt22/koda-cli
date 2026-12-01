# Command reference

Most commands take an **entry reference** as their first argument — either a **numeric index** (e.g. `5`, shown by `koda l`) or a **shortcut** (a string alias you assign with `-s` at save time, e.g. `koda a "..." -s glog`). In the examples below, names like `glog` and `web-srv` are shortcuts.

### Add

Save a new entry from arguments, heredoc, stdin, or `$EDITOR`.

```bash
koda a "docker compose up --build" -t docker -s dc
koda a "npm run dev" -t work
koda a "psql -h localhost -U admin" --title "Local Postgres"
koda a              # opens $EDITOR
```

Use `--title` to attach a human-readable display label (single line). The title is shown by `koda show` and is also matched by `-q/--query` searches.

Heredoc for multi-line content:

```bash
koda a -t infra <<'EOF'
FROM python:3.12-slim
RUN pip install uv
WORKDIR /app
EOF
```

Pipe any command output directly into `koda a`:

```bash
history | grep ffmpeg | tail -1 | koda a -t ffmpeg
kubectl get pods -o wide    | koda a -t k8s
```

Content source precedence: **text arguments > piped stdin > `$EDITOR`**. When
arguments are given, piped stdin is ignored (with a warning on stderr). This
keeps `koda a "text"` working in non-interactive shells (cron, IDE tasks,
sandboxes) where stdin is not a TTY.

---

### Shortcuts (`-s` / `--shortcut`)

Assign a memorable string alias to any entry and use it instead of a numeric index.

```bash
# Save with a shortcut (-s is short for --shortcut)
koda a "kubectl rollout restart deploy/api" -t k8s -s restart

# Use the shortcut anywhere an index is accepted
koda r restart
koda x restart
koda s restart
koda d restart

# Default command — no subcommand needed (when defaults.cmd = raw)
koda restart          # → koda raw restart

# List all entries that have shortcuts
koda l -S
koda l -S --sort-by shortcut
```

To change or remove a shortcut, open the entry with `edit` — the `shortcut:` field appears in the metadata footer.

---

### Raw — body-only output

Print the entry body to stdout (no Rich formatting). Use for pipes, `eval`, and command substitution.

```bash
koda r web-srv        # by shortcut
koda r 5              # by index
koda r                # latest entry
echo 5 | koda r       # ref from stdin
```

**Command substitution — embed a stored value inside any command:**

```bash
# Capture the public IP of a freshly launched instance (changes every time)
aws ec2 describe-instances --filters "Name=tag:Name,Values=web" \
  | jq -r '.Reservations[0].Instances[0].PublicIpAddress' | koda a -t aws -s web-ip

# Embed in follow-up commands — no re-running the query, no copy-paste
ssh -i ~/.ssh/prod.pem ec2-user@$(koda r web-ip)
curl http://$(koda r web-ip):8080/healthz
ansible web -i "$(koda r web-ip)," -m ping

# Same with shell aliases: kr = koda raw, kd r = koda raw with kd prefix
ssh -i ~/.ssh/prod.pem ec2-user@$(kr web-ip)
curl http://$(kd r web-ip):8080/healthz
```

**Workflow example — capture a transient value once, reuse in requests:**

> **Security note**: Do not store passwords, API keys, or tokens.
> All entries are saved as plaintext Markdown files, and Git sync will expose
> them in plaintext in the sync repository. Use this pattern for non-sensitive
> transient values only (container IPs, port numbers, generated paths, etc.).

```bash
# Step 1: capture an ephemeral value
docker inspect web \
  | jq -r '.[0].NetworkSettings.IPAddress' \
  | koda a -t docker -s web-ip

# Step 2: reuse it in subsequent commands — no copy-paste
curl http://$(koda r web-ip):3000/healthz

# Update when the value changes
koda e web-ip   # opens $EDITOR
```

`raw` prints the body exactly as stored, byte-for-byte — comments, whitespace, and trailing newlines are preserved. Use `show` to see the entry with its metadata.

```bash
koda a 'echo hello  # this is a comment'
koda r 5    # → echo hello  # this is a comment
koda s 5    # → echo hello  # this is a comment (with metadata)
```

---

### List

```bash
koda l                          # all entries ordered by display index
koda l -q "docker"              # substring search on body or title
koda l -t linux                 # filter by tag substring
koda l -T archive               # exclude entries tagged "archive"
koda l -S                       # only entries that have a shortcut
koda l -l 50 -p 2              # 50 entries per page, page 2
koda l -b created_at --desc     # sort by creation date descending
koda l --columns idx,uid,sc,tags,content,created_at   # all columns
koda l --columns idx,content    # minimal view
koda l -d body                  # show body preview in content column
koda l -d title                 # show title (falls back to body preview if unset)
koda l -d full                  # show entire body, ignoring rows/truncate
koda l -d both                  # bold title line + body preview below
```

Default columns: `IDX`, `SC`, `Tags`, `Content`. Available columns: `idx`, `uid`, `sc`, `tags`, `title`, `content`, `created_at` (`idx` is required).
Sort columns: `idx`, `uid`, `tags`, `content`, `title`, `description`, `created_at`, `modified_at`, `shortcut`.

**Display modes (`--display` / `-d`):** Control what the Content column cell shows.

| Mode | Content cell |
|---|---|
| `title` | Entry title; falls back to body preview when title is unset (default) |
| `body` | Body preview, respecting `--rows` and `--truncate` (original behaviour) |
| `full` | Full body — all lines, no truncation |
| `both` | Bold title line followed by body preview; without a title, just the body preview |

---

### Execute (`exec`) — run a saved command

Run a saved entry as a shell command, with optional variable substitution.

```bash
# Without koda — retype or search history every time
kubectl logs -f deployment/api-gateway --tail=200 -n production --timestamps=true

# Save once
koda a "kubectl logs -f deployment/\$1 --tail=200 -n production --timestamps=true" -t k8s -s klogs
```

```bash
koda x klogs -V api-gateway    # run by shortcut with substitution
koda x klogs -V worker         # different deployment, same flags
koda x 12                      # run by index
koda x klogs -V worker -n      # --dry-run: print the resolved command, don't run it
```

**Append arguments at call time — `koda x <ref> [args…]`:**

Anything after the ref is passed to the command. If the body doesn't use it, it's appended at the end — like extra words after a shell alias — so one snippet covers both the bare and the parameterized case, with no `$1`/`${}` needed:

```bash
koda a "docker compose up -d" -s dcu

koda x dcu                 # → docker compose up -d
koda x dcu llama-server    # → docker compose up -d llama-server
koda x dcu web db          # → docker compose up -d web db
```

If the body *does* reference positional parameters, the args fill them instead, and `${1:-default}` supplies a fallback when none are passed:

```bash
koda a 'kubectl logs $1 --tail=100' -s klog
koda x klog mypod          # → kubectl logs mypod --tail=100

koda a 'echo Hello ${1:-world}' -s greet
koda x greet               # → Hello world
koda x greet Alice         # → Hello Alice
```

The args become the shell's real positional parameters (`$1`, `$2`, `"$@"`), so a value with spaces stays one word. Put `--` before anything that looks like an option (`koda x dcu -- --build`); koda's own flags (`-V`, `-f`, `-n`) are otherwise consumed by koda. This is distinct from `-V`, which does textual `$1`/`${KEY}` substitution *before* the shell runs — use `-V` when you need to drop a value into the middle of the body.

**Preview before running — `--dry-run` / `-n`:**

`koda x <ref> -n` prints the exact command that *would* run (variables already substituted) without executing it. It also skips the remote-confirmation prompt and shell validation, which makes it useful for checking an unreviewed `source=remote` entry before trusting it.

```bash
koda x deploy -V env=prod -n   # → sh -c 'kubectl apply -f prod/ && ...'
```

> The body is printed verbatim, including any terminal escape sequences it might contain. To inspect a *fully untrusted* entry, redirect the output to a file (`koda x <ref> -n > preview.txt`) rather than rendering it directly in your terminal.

**Deferred command substitution — `\$()` expands at exec time, not at save time:**

When you escape `$` with a backslash in `koda a "..."`, the shell stores the literal text `$(...)` unchanged. `koda x` then passes it to the shell, which evaluates it at that moment. This is useful for values that change on every run.

```bash
# Save once — \$() is stored literally
koda a "tar czf ~/backups/src-\$(date +%Y%m%d-%H%M).tar.gz ./src" -t backup -s backup

# Each invocation stamps the current date and time
koda x backup   # runs: tar czf ~/backups/src-20260505-1430.tar.gz ./src
koda x backup   # runs: tar czf ~/backups/src-20260506-0910.tar.gz ./src
```

**Multi-line scripts — the whole body runs in one shell:**

A saved entry is not limited to a single line. `koda x` passes the entire body to the shell as one program, so variables, loops, functions, and heredocs all work across lines. Save a script with `koda a` (open `$EDITOR` with no argument, or pipe it in) and run it later by shortcut.

```bash
# Pipe a multi-line script into a new entry
printf 'a=1\nb=2\necho "sum=$((a + b))"\n' | koda a -s sum
koda x sum            # → sum=3
```

```bash
# A for-loop body kept as one runnable entry
koda a -s ping3       # opens $EDITOR; paste:
#   for host in web db cache; do
#     echo "pinging $host"; ping -c1 "$host" >/dev/null && echo "  ok"
#   done
koda x ping3
```

```bash
# Function definitions and heredocs survive too
printf 'greet() {\n  echo "hi $1"\n}\ngreet "$1"\n' | koda a -s greet
koda x greet -V world   # → hi world
```

**Group entries — a playlist of other entries:**

If a body is a list of `@<ref>` references (one per line, every line starting with `@`), `koda x` treats it as a **group**: it expands the references and runs each child sequentially, like a lightweight task runner. The `@<ref>` is an index or shortcut.

```bash
koda a "docker compose down" -s dcd
koda a "docker compose up -d" -s dcu
koda a "docker compose logs -f" -s dcl

koda a -s restart        # opens $EDITOR; paste:
#   @dcd
#   @dcu         # comments and blank lines are ignored
#   @dcl -f
koda x restart           # runs dcd, then dcu, then `dcl -f`, in order
```

- **Per-line args.** Text after a ref on a line is passed to that child, with the same rules as call-time args: it fills `$1`/`"$@"` if the child body references them, otherwise it's appended (`@dcl -f` → `docker compose logs -f`).
- **Nesting.** A child that is itself a group expands recursively. Cycles (`@a` → `@b` → `@a`) are detected and rejected, and nesting is capped at 10 levels deep.
- **Parameterize with `-V`.** `-V` substitutes into the group body *before* it's parsed, so `@${SVC}` resolves to a different child per call (`koda x grp -V SVC=web`). Trailing args directly after a group ref are not supported yet — use `-V`.
- **Fail fast.** The whole plan is resolved before anything runs, so an unknown ref aborts with nothing executed. The first child to exit non-zero stops the group, and `koda x` exits with that child's code. Progress lines (`→ [2] dcl (3/3)`) go to stderr, keeping stdout clean for the children's own output.
- **Remote confirmation.** If the group itself or any expanded child is `source=remote`, `koda x` prompts once before running the whole group (listing the remote entries); `-f` skips it and `exec.confirm_remote=false` disables it, same as a single entry.
- **Preview with `-n`.** `koda x <group> -n` prints one resolved command per child, in execution order, without running anything.

> **Security**: only store trusted commands. `exec` runs the body through the configured shell (`sh` by default). A group runs each referenced entry, so the same caution applies to every child it pulls in.

---

### Variable substitution (`-V` / `--var`)

Embed placeholders in a saved entry; fill them in at recall time with `-V`.

| Style | Placeholder | How to pass |
|---|---|---|
| Named | `${host}` | `-V KEY=VALUE` |
| Positional | `$1`, `$2`, ... | `-V value` or `-V val1,val2` (comma-separated, left-to-right) |

```bash
# Save a template with a positional placeholder
koda a "gcloud storage cp \$1 gs://my-company-analytics-prod/uploads/" -t gcloud -s upload

# Run with different values — no need to retype the bucket path
koda x upload -V ./report.csv
koda x upload -V ./summary.csv

# Named substitution — swap one variable by name
koda a "aws s3 sync ./dist s3://acme-frontend-\${env}-us-east-1/app/" -t aws -s deploy
koda x deploy -V env=prod
koda x deploy -V env=staging

# Multiple positional values
koda a "rsync -avz \$1 \$2" -t rsync
koda r 8 -V /src/path -V user@host:/dest
koda r 8 -V '/src/path,user@host:/dest'    # same result, comma-separated

# Mix named and positional
koda r 9 -V 'admin,5432' -V host=db.example.com -V name="new york"
# → connect admin@db.example.com:5432 as new york
```

Positional values are comma-separated within a single `-V` flag. Use `"..."` inside the flag to include spaces or commas in a value: `-V '"hello world","foo,bar"'`.

Values follow CSV quoting rules: `"..."` preserves spaces and commas, a literal
double quote inside a value is written as `""` (doubled), and backslashes are
literal characters, not escapes. Example: `-V '"say ""hi""","a\b"'` passes the
values `say "hi"` and `a\b`.

---

### Edit

Open the entry's **Markdown file** directly in `$EDITOR`. You edit the real `.md` — the YAML frontmatter (`title`, `shortcut`, `tags`, `description`, …) at the top and the body below it — so every field is right there in one file. There is no separate metadata footer template.

```bash
koda e web-srv        # by shortcut
koda e 5              # by index
koda e                # latest entry
```

The file looks like this (see [Markdown file format](storage.md#markdown-file-format) for the full spec):

```markdown
---
title: My Deploy Script
shortcut: dc
tags:
- docker
- work
---
kubectl apply -f deploy/ && kubectl rollout status deploy/api
```

Change a frontmatter value to update it; delete a human key (or leave it empty) to clear that field. The body is stored verbatim. Reviewing an entry with `edit` also marks it **trusted** (`source='local'`), clearing any remote-edit warning on `koda x` — see [Obsidian and external editing](storage.md#obsidian-and-external-editing).

---

### Pick — interactive launcher (fzf)

Interactively select an entry with `fzf`, then run an action. Requires [`fzf`](https://github.com/junegunn/fzf) and an interactive TTY.

```bash
koda p -x                      # pick from all entries, execute immediately
koda p -x -q docker -t dev     # pre-filter by query and tag, then pick
```

**Compound patterns — use pick as a selector:**

```bash
koda x "$(koda p -p)"          # pick IDX, pass to exec
kd x "$(kd p -p)"              # kd prefix
kx "$(kp -p)"                  # two-letter alias
```

Other action flags: `-e` edit, `-r` raw, `-s` show.
`-p` (print IDX only) cannot be combined with action flags.

---

### Show

Display a single entry with full metadata.

```bash
koda s web-srv        # by shortcut
koda s 5              # by index
echo 5 | koda s       # ref from stdin
```

---

### Remove

Delete one or more entries.

```bash
koda d web-srv              # by shortcut
koda d 5                    # by index
koda d 1 3 5-8              # multiple entries and ranges
koda d -t archive           # delete all tagged "archive"
koda d -q "tmp"             # delete entries matching body substring
koda d --all -f             # delete everything (--all always requires -f)
```

---

### Copy

Duplicate an entry. The body and tags are copied; the shortcut is not.

```bash
koda c web-srv        # by shortcut
koda c 5              # by index
```

---

### Tag

```bash
koda t 1 3 5 -t work          # add tag to individual entries
koda t 2-6 -t archive         # add tag to a range
koda t 1 3-5 7 -T old         # remove tag from mixed selection
koda t 1 -t new -T old        # add one tag and remove another in one command
```

Re-tagging with an already-present tag is idempotent (no-op).

---

### Tags (`-t` / `--tag`)

Assign one or more tags to an entry at save time; use them to filter across commands.

```bash
koda a "docker compose up" -t docker,dev     # assign multiple tags at add time
koda l -t docker                             # filter list by tag substring
koda l -T archive                            # exclude entries tagged "archive"
koda d -t tmp                                # delete all entries tagged "tmp"
koda p -x -t dev                             # pick + exec, pre-filtered by tag
```

Use `tag` (subcommand) to add or remove tags on existing entries in bulk — see [Tag](#tag).

---

### Reorder entries (`move`, `swap`, `shift`, `compact`)

Each entry has a display index (`IDX`) you can freely rearrange — useful for keeping frequently used snippets at low numbers.

```bash
koda w 3 0        # swap display positions of entries 3 and 0
koda m 7 1        # move entry 7 to empty position 1
koda h 1          # shift entries at index 1+ up by 1 (makes room at 1)
koda h 1 -c 3     # shift up by 3 positions
koda h 5 -c -1    # shift entries from index 5 downward by 1
koda k            # reassign all indices to 0..n-1, fill gaps
```

`move` requires the destination index to be unoccupied. Use `shift` to make room first, or `swap` to exchange two occupied positions.

---

### Configuration (`config`)

```bash
koda g                           # show all settings with source
koda g get defaults.cmd          # print a single value
koda g set defaults.cmd list     # write to config file
koda g unset list.per_page       # remove key (reverts to built-in default)
koda g reset -f                  # delete config file without prompt
koda g edit                      # open config in $EDITOR
koda g path                      # print config file path
```

## Recommended aliases

Two patterns are available. Choose one based on how much you want to shorten your workflow.

---

### kd prefix — minimal (`alias kd='koda'` only)

Register only `kd` as an alias for `koda`, then use koda's built-in single-letter aliases for subcommands (`kd a`, `kd x`, `kd p -x`, etc.). No risk of conflicting with other tools.

```bash
# Add to ~/.zshrc or ~/.bashrc
alias kd='koda'
```

Usage with kd prefix:

```bash
kd a "npm run dev" -t work            # add
kd l -q docker                        # list
kd s web-srv                # show
kd e web-srv                # edit
kd r web-srv                # raw
kd x web-srv -V localhost   # exec
kd p -x -q docker           # pick + exec
kd d web-srv                # remove
kd t 1 3-5 -t archive       # tag
kd g set defaults.cmd list  # config set
```

---

### Two-letter alias — full set

Register a two-letter alias for every subcommand. Shorter to type, but check for conflicts before adding.

> **Note**: This pattern assigns `kd` to `koda remove`. If you already have `alias kd='koda'` (kd prefix), remove that line first.

```bash
# Add to ~/.zshrc or ~/.bashrc
alias ka='koda add'
alias kl='koda list'
alias ks='koda show'
alias ke='koda edit'
alias kr='koda raw'
alias kx='koda exec'
alias kp='koda pick'
alias kd='koda remove'   # ← replaces kd='koda' if you had kd prefix
alias kc='koda copy'
alias km='koda move'
alias kw='koda swap'
alias kh='koda shift'
alias kk='koda compact'
alias kt='koda tag'
alias kg='koda config'
```

Run `alias` in your shell to check for conflicts before adding these.
