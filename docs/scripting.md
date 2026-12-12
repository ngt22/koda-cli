# Scripting and AI agents

What a shell script, a cron job, CI or an AI agent needs in order to drive koda without a person at the keyboard. The commands themselves are shown by example in the [Command reference](commands.md).

| Task | Command |
|---|---|
| List entries | `koda list --json` |
| Find by text or tag | `koda list --json -q TEXT`, `koda list --json -t TAG` |
| Read the text of one entry | `koda raw <ref>` |
| Read one entry with its metadata | `koda show <ref> --json` |
| Save | `koda add "TEXT" -t TAG -s NAME --quiet --print-uid` |
| Run | `koda exec <ref> [args…]`; `-n` prints the command instead of running it |
| Delete | `koda remove <ref> -f` |

## Ground rules

- **Name the subcommand.** `koda <ref>` without a subcommand follows the `defaults.cmd` setting (`raw` unless changed; `exec` runs the entry), so write `koda raw <ref>` or `koda r <ref>`.
- **Name the entry.** Most commands act on the latest entry when the ref is left out, and the latest entry changes whenever something is saved.
- **Read `raw` and `--json`, not the tables.** `koda list` and `koda show` print tables and headers for people, laid out for the terminal width and the `list.*` settings. `raw` prints the body and nothing else, and `--json` prints every key of every matching entry.
- **Try things in a separate vault.** `KODA_VAULT_PATH` points koda at another vault folder and `KODA_CONFIG_PATH` at another config file, so a test never touches the real ones. A vault outside `$HOME` also needs `KODA_VAULT_PATH_OVERRIDE=1`:

  ```bash
  export KODA_VAULT_PATH="$(mktemp -d)" KODA_VAULT_PATH_OVERRIDE=1
  koda add "echo isolated" -s iso --quiet
  koda list --json
  ```

- **Keep secrets out.** Entries are plaintext files, and Git sync commits them as they are.

## Identifying an entry

| Identifier | Accepted as a ref | How stable it is |
|---|---|---|
| `uid` | No | Set once when the entry is created and never changed by koda. It is stored in the entry's file, so it is the same on every machine. |
| Shortcut | Yes | Stays until someone edits the `shortcut:` line of the entry. |
| Index (`idx`) | Yes | Changes with `move`, `swap`, `shift` and `compact`, and when sync finds two entries on the same index. |

Refer to an entry by its **shortcut** in commands, and keep its **`uid`** when you need to recognise the same entry again later. An index is safe to use right after you looked it up.

```bash
uid=$(koda add "kubectl get pods -A" -t k8s --quiet --print-uid)   # save, keep the uid

# Later: find the entry again by its uid
idx=$(koda list --json | jq -r --arg u "$uid" '.[] | select(.uid == $u) | .idx')
koda raw "$idx"                                    # commands take the index
grep -l "^uid: $uid$" ~/.local/share/koda/entries/*.md     # the entry's file
```

`--print-uid` and `--print-idx` print the new entry's uid and index to stdout, the uid first when both are given, one per line. Pass `--quiet` with them: without it the `Saved …` line follows on stdout too.

## JSON output

`koda list --json` prints the matching entries as a JSON array, `[]` when nothing matches, and `koda show <ref> --json` prints one object. Each entry has these keys:

| Key | Value |
|---|---|
| `uid` | Stable id, an opaque string (16 hex characters for entries created by the current koda) |
| `idx` | Index (number) |
| `content` | Body text |
| `tags` | Array of strings, empty when untagged |
| `shortcut`, `title`, `description` | String, or `null` when unset |
| `created_at`, `modified_at` | `YYYY-MM-DD HH:MM:SS` in local time, no time zone |
| `source` | `local` (reviewed on this machine) or `remote` (not reviewed yet) |
| `props` | Object of the frontmatter keys koda does not manage (`type`, Obsidian properties, your own fields), in file order with their YAML values; `{}` when there are none |

- `list --json` takes the same filters as the table view (`-q`, `-t`, `-T`, `-S`, `--type`, `--lists`, `--templates`) and ignores paging: every match is printed.
- The order follows `--sort-by` / `--desc` and the `list.sort_by` / `list.desc` settings (index order unless changed). Sort in `jq` when the order matters.
- `-t` and `-T` match by substring: `-t dev` also returns entries tagged `devops`. Filter in `jq` for an exact tag.
- The file path is not part of the output. Find the file by its uid, as shown above.
- `koda config --json` prints the resolved settings as one nested object, `{"section": {"key": value}}`.

```bash
koda l --json -t k8s | jq -r '.[] | "\(.idx)\t\(.shortcut // "-")\t\(.content | split("\n")[0])"'
koda l --json | jq -r '.[] | select(.tags | any(. == "dev")) | .idx'   # exact tag
koda s deploy --json | jq -r .source      # local or remote
koda g --json | jq -r .vault.path         # where the vault is
```

## Creating and changing entries

**With `koda add`.** The text comes from the arguments or from stdin, and `-t`, `-s`, `--title` and `--description` set the metadata. An entry saved this way is trusted (`source=local`) from the start.

```bash
koda add "terraform plan -out=tfplan" -t tf -s tfplan --quiet
generate-report | koda add -t report --title "Nightly report" --quiet
```

- `koda add "text"` still reads stdin to its end before it saves. Where stdin is a pipe that stays open, add `</dev/null`.
- Two entries saved in the same second with identical text get the same `uid` and show up as one entry ([Markdown file format](storage.md#markdown-file-format)). Leave a second between such saves.

**With a template.** `koda add --from <template> -V KEY=VALUE ...` fills every field from `-V` and saves the result; a missing required field exits with status 1 and names it. `koda l --templates --json` lists the templates with their `fields` and `output` under `props`; built-ins have `"source": "builtin"` and `idx: null`. Read one with `koda r <name>` for vault templates, and preview the result with `-n`.

```bash
koda a --from song -V title="Some Song" -V artist="Some Artist" -V released=2025-04-01 --quiet --print-uid
```

**By writing files.** A `.md` file placed in `entries/` becomes an entry on the next koda command, and changing or deleting a file changes or removes the entry. The rules are in [Writing an entry file by hand](storage.md#writing-an-entry-file-by-hand). Two things differ from `koda add`:

- The entry starts unreviewed (`source=remote`), and an entry whose body is changed in its file becomes unreviewed again. `koda x` asks before it runs such an entry, and refuses when there is no terminal to ask on. A person reviews the entry with `koda edit <ref>`. `koda x <ref> -f` skips the check for one run; in an unattended script that switches the protection off for whatever the entry contains at that moment ([Remote trust boundary](sync.md#remote-trust-boundary)). Changing only the frontmatter (tags, title, shortcut) keeps the review state.
- A `shortcut:` typed into a file is not checked: if another entry already uses it, one of the two silently loses it.

**Removing.** `koda remove <ref> -f` deletes without the confirmation, and `-f` is required when there is no terminal. Deleting the file has the same effect. The other entries keep their indices.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success (also when you leave `pick` without choosing) |
| `1` | Invalid argument or value, or koda refused to act: no terminal for a confirmation, an unreviewed entry, a missing or occupied index in `move` / `swap` / `shift`, a failed git command |
| `2` | No entry matches the reference (index or shortcut). The option parser also returns `2` for an unknown option or a missing argument |
| `3` | You answered "no" at a confirmation prompt |
| `4` | The cache database could not be opened or read |

`koda x` hands over to the shell, so its exit status is the command's own. A group stops at the first failing child and returns that child's status.

## Without a terminal

In cron, CI and pipes:

- `koda remove` needs `-f`, and `koda x` refuses an unreviewed (`source=remote`) entry unless you pass `-f` or have reviewed it with `koda edit`.
- `koda add "text"` reads stdin to its end before saving; add `</dev/null` where stdin is a pipe that stays open.
- `koda r`, `koda s` and `koda x` without a ref read one from stdin (`echo 5 | koda r`) and fall back to the latest entry when stdin is empty.
- `koda pick` needs an interactive terminal and `fzf`.
- `raw` and `--json` write plain text to stdout with no colour or wrapping, and their errors and warnings go to stderr, so `$(koda r …)` and `| jq` stay clean.
