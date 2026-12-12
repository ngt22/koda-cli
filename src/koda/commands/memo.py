"""Memo CRUD and display commands: add, remove, copy, edit, list, show, raw, tag."""

import json
import re
import sys
import tempfile
from pathlib import Path

import typer
from rich.table import Table
from rich.text import Text

from ..cli_utils import ExitCode, confirm, entries, exit_error, plural
from ..cmd_helpers.display import first_line, print_memo
from ..cmd_helpers.parsing import parse_indices, parse_tag_args
from ..completion import complete_ref, complete_tag, complete_type
from ..config import COLUMN_DEFS, DISPLAY_MODES, VALID_LIST_COLUMNS
from ..constants import TAG_SEPARATOR
from ..main import RESERVED_SHORTCUTS, SORT_HELP, VAR_HELP, app
from ..md_store import MdEntry, read_entry, write_entry
from ..models import compute_uid, now_str
from ..reconcile import sync_path
from ..runtime import (
    _read_stdin_refs,
    _validate_list_columns,
    console,
    delete_entry,
    emit_raw,
    entry_file,
    get_config,
    get_db,
    get_entries_dir,
    init_db,
    launch_editor,
    resolve_ref,
    resolve_sort,
    single_stdin_ref,
)


def _write_new_entry(
    content: str,
    tags: str,
    shortcut: str | None,
    title: str | None,
    description: str | None = None,
    trusted: bool = True,
) -> MdEntry:
    """Write a new ``.md`` and cache it; ``trusted=False`` keeps it ``source='remote'``."""
    now = now_str()
    entries_dir = get_entries_dir()
    entry = MdEntry(
        content=content,
        uid=compute_uid(content, now),
        idx=get_db().allocate_idx(),
        shortcut=shortcut,
        tags=tags,
        title=title,
        description=description,
        created_at=now,
        modified_at=now,
    )
    path = write_entry(entries_dir, entry)
    sync_path(get_db(), entries_dir, path, blessed=trusted)
    return entry


def _validate_shortcut(shortcut: str | None) -> str | None:
    if shortcut is not None and not shortcut.strip():
        exit_error("Shortcut cannot be empty. Omit -s to save without one.")
    if shortcut and len(shortcut) == 1 and shortcut in RESERVED_SHORTCUTS:
        exit_error(f"Shortcut {shortcut!r} is reserved as a 1-letter subcommand alias.")
    return shortcut


def _validate_title(title: str | None) -> str | None:
    if title is None:
        return None
    stripped = title.strip()
    if not stripped:
        exit_error("Title cannot be empty. Omit --title to save without one.")
    if "\n" in title:
        exit_error("Title must be a single line.")
    return stripped


def _add_impl(
    text: list[str] | None = None,
    tag: list[str] | None = None,
    shortcut: str | None = None,
    quiet: bool = False,
    print_uid: bool = False,
    print_idx: bool = False,
    title: str | None = None,
    description: str | None = None,
) -> None:
    shortcut = _validate_shortcut(shortcut)
    title = _validate_title(title)
    init_db()
    content = ""

    if text:
        content = " ".join(text)
        if not sys.stdin.isatty() and sys.stdin.read().strip():
            print(
                "Warning: ignoring piped stdin because text arguments were given.",
                file=sys.stderr,
            )
    elif not sys.stdin.isatty():
        content = sys.stdin.read().strip()
    else:
        with tempfile.NamedTemporaryFile(suffix=".tmp", mode="w+", delete=False) as tf:
            temp_path = tf.name
        try:
            launch_editor(temp_path)
            with open(temp_path) as f:
                content = f.read().strip()
        finally:
            Path(temp_path).unlink(missing_ok=True)

    if not content:
        exit_error("Aborted: Empty content.", style="yellow")

    content = content.encode("utf-8", "surrogateescape").decode("utf-8", "ignore")

    formatted_tags = TAG_SEPARATOR.join(dict.fromkeys(parse_tag_args(tag)))

    if shortcut and get_db().get_memo_by_shortcut(shortcut) is not None:
        exit_error(f"Shortcut {shortcut!r} is already in use.")

    entry = _write_new_entry(content, formatted_tags, shortcut, title, description)
    uid, new_idx = entry.uid, entry.idx
    assert uid is not None

    if print_uid:
        sys.stdout.write(uid + "\n")
    if print_idx:
        sys.stdout.write(str(new_idx) + "\n")
    if not quiet:
        meta = f" | tags: {formatted_tags}" if formatted_tags else ""
        meta += f" | sc=[bold green]{shortcut}[/bold green]" if shortcut else ""
        meta += f" | title: {title}" if title else ""
        console.print(f"[green]Saved [{new_idx}] ({uid}){meta}[/green]")


@app.command(rich_help_panel="Core")
def add(
    text: list[str] | None = typer.Argument(
        None, help="Text to save (optional if using stdin or $EDITOR)."
    ),
    tag: list[str] | None = typer.Option(
        None,
        "--tag",
        "-t",
        help="Comma-separated tag(s); repeat -t for more.",
        autocompletion=complete_tag,
    ),
    shortcut: str | None = typer.Option(
        None, "--shortcut", "-s", help="Short alias for this entry (e.g. 'deploy')."
    ),
    title: str | None = typer.Option(
        None, "--title", help="Human-readable display label (single line, no alias)."
    ),
    description: str | None = typer.Option(
        None, "--description", help="One-line summary stored in the entry's frontmatter."
    ),
    quiet: bool = typer.Option(
        False, "--quiet", help="Suppress the success message (for scripting)."
    ),
    print_uid: bool = typer.Option(
        False, "--print-uid", help="Print the new entry's uid to stdout."
    ),
    print_idx: bool = typer.Option(
        False, "--print-idx", help="Print the new entry's idx to stdout."
    ),
):
    """Create an entry from arguments, stdin, or your editor. Alias: `koda a`."""
    _add_impl(
        text,
        tag,
        shortcut,
        quiet=quiet,
        print_uid=print_uid,
        print_idx=print_idx,
        title=title,
        description=description,
    )


@app.command(name="remove", rich_help_panel="Core")
def rm(
    indices: list[str] | None = typer.Argument(
        None,
        help="Entry indices, ranges (e.g. 1 3 5-8), or a single shortcut. Default: latest.",
        autocompletion=complete_ref,
    ),
    tag: str | None = typer.Option(
        None,
        "--tag",
        "-t",
        help="Delete entries whose tags match this substring.",
        autocompletion=complete_tag,
    ),
    query: str | None = typer.Option(
        None, "--query", "-q", help="Substring match on memo body or title."
    ),
    all_entries: bool = typer.Option(False, "--all", help="Delete ALL entries (requires -f)."),
    force: bool = typer.Option(False, "--force", "-f", help="Delete without prompting."),
):
    """Delete entries. Defaults to latest; supports ranges, -t, -q, and --all for batch.

    Alias: `koda d`.
    """
    if all_entries and not force:
        exit_error("--all requires -f/--force.")

    init_db()
    is_batch = bool(
        tag
        or query
        or all_entries
        or (indices and (len(indices) > 1 or re.search(r"\d-\d", indices[0])))
    )

    if is_batch:
        if indices:
            idx_list = parse_indices(indices)
            target_rows = []
            for idx in idx_list:
                row = get_db().get_memo_by_idx(idx)
                if row is None:
                    console.print(f"[yellow]No entry at index {idx}, skipping.[/yellow]")
                else:
                    target_rows.append(row)
        else:
            target_rows = get_db().get_memos(query=query, tag=tag, sort_by="idx")

        if not target_rows:
            console.print("[yellow]No matching entries.[/yellow]")
            return

        n = len(target_rows)
        console.print(f"\n[bold red]About to delete {entries(n)}:[/bold red]")
        for row in target_rows[:10]:
            console.print(f"  [{row.idx}] ({row.uid}) {first_line(row.content)[:60]}")
        if n > 10:
            console.print(f"  ... and {n - 10} more")

        if not force and not confirm(f"\nDelete {entries(n)}?"):
            exit_error("Cancelled.", code=ExitCode.CANCELLED, style="yellow")

        for row in target_rows:
            delete_entry(row)
        console.print(f"[red]Deleted {entries(n)}.[/red]")

    else:
        row = resolve_ref(indices[0] if indices else None)
        print_memo(row)
        console.print("\n[bold red]This entry will be deleted.[/bold red]")

        if not force and not confirm("Delete this entry?"):
            exit_error("Cancelled.", code=ExitCode.CANCELLED, style="yellow")

        delete_entry(row)
        console.print(f"[red]Deleted [{row.idx}]: {first_line(row.content)[:50]}...[/red]")


@app.command(name="copy", rich_help_panel="Core")
def copy(
    ref: str | None = typer.Argument(
        None, help="Source entry index or shortcut (default: latest).", autocompletion=complete_ref
    ),
):
    """Duplicate an entry to a new row (same body and tags, no shortcut). Alias: `koda c`."""
    init_db()
    row = resolve_ref(ref)
    entry = _write_new_entry(
        row.content or "",
        row.tags or "",
        None,
        row.title,
        row.description,
        trusted=row.source != "remote",
    )
    console.print(f"[green]Copied [{row.idx}] → [{entry.idx}] ({entry.uid}).[/green]")


@app.command(rich_help_panel="Core")
def edit(
    ref: str | None = typer.Argument(
        None, help="Entry index or shortcut to edit (default: latest).", autocompletion=complete_ref
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress the success message."),
):
    """Open the entry's ``.md`` in $EDITOR; saving marks it reviewed (trusted). Alias: `koda e`."""
    init_db()
    row = resolve_ref(ref)
    path = entry_file(row)
    if path is None or not path.exists():
        exit_error(
            "Entry file not found. The cache may be stale; run `koda reindex`.",
            code=ExitCode.NOT_FOUND,
        )

    launch_editor(str(path))

    if not path.exists():
        get_db().delete_by_uid(row.uid)
        if not quiet:
            console.print(f"[red]Entry [{row.idx}] file removed.[/red]")
        return

    entry = read_entry(path)
    if not (entry.content or "").strip():
        exit_error("Entry body is empty. Use `koda remove` to delete an entry.", style="yellow")
    entry.uid = row.uid
    if not entry.created_at:
        entry.created_at = row.created_at
    if entry.idx is None:
        entry.idx = row.idx
    entry.modified_at = now_str()
    write_entry(get_entries_dir(), entry, path=path)
    sync_path(get_db(), get_entries_dir(), path, blessed=True)
    if not quiet:
        console.print(f"[green]Entry [{row.idx}] updated.[/green]")


def _emit_list_json(
    query: str | None,
    tag: str | None,
    exclude_tag: str | None,
    shortcuts_only: bool,
    sort_by: str | None,
    desc: bool | None,
    entry_type: str | None = None,
) -> None:
    init_db()
    sort_col, desc = resolve_sort(sort_by, desc)
    rows = get_db().get_memos(
        query,
        tag,
        exclude_tag,
        shortcuts_only,
        limit=None,
        sort_by=sort_col,
        desc=desc,
        entry_type=entry_type,
    )
    sys.stdout.write(json.dumps([r.to_dict() for r in rows], ensure_ascii=False, indent=2) + "\n")


def _build_content_cell(
    memo,
    display_mode: str,
    rows_value: int | None,
    truncate: int,
) -> Text | str:
    content_lines = (memo.content or "").splitlines()

    def _preview_lines() -> list[str]:
        if rows_value is None:
            lines = content_lines if content_lines else [""]
        else:
            lines = content_lines[:rows_value] if content_lines else [""]
            if content_lines and len(content_lines) > rows_value:
                lines = lines + ["..."]
        if truncate > 0:
            ellipsis = "..."
            if truncate <= len(ellipsis):
                lines = [line[:truncate] for line in lines]
            else:
                lines = [
                    line if len(line) <= truncate else line[: truncate - len(ellipsis)] + ellipsis
                    for line in lines
                ]
        return lines

    if display_mode == "body":
        return "\n".join(_preview_lines())

    if display_mode == "title":
        if memo.title:
            cell = Text()
            cell.append(memo.title, style="bold")
            return cell
        return "\n".join(_preview_lines())

    if display_mode == "full":
        return "\n".join(content_lines) if content_lines else ""

    # both
    cell = Text()
    if memo.title:
        cell.append(memo.title, style="bold")
        preview = "\n".join(_preview_lines())
        if preview:
            cell.append("\n" + preview)
    else:
        cell.append("\n".join(_preview_lines()))
    return cell


def _list_memos_impl(
    query: str | None = None,
    tag: str | None = None,
    exclude_tag: str | None = None,
    shortcuts_only: bool = False,
    per_page: int | None = None,
    page: int = 1,
    sort_by: str | None = None,
    desc: bool | None = None,
    rows: str | None = None,
    truncate: int | None = None,
    columns: list[str] | None = None,
    display: str | None = None,
    entry_type: str | None = None,
) -> None:
    init_db()

    if columns is None:
        columns = get_config().list_columns
        _validate_list_columns(columns, "list.columns")
    if per_page is None:
        per_page = get_config().list_per_page
    elif per_page < 1:
        exit_error("--per-page must be >= 1.")
    sort_col, desc = resolve_sort(sort_by, desc)
    if rows is None:
        rows = str(get_config().list_rows)
    if truncate is None:
        truncate = get_config().list_truncate
    elif truncate < 0:
        exit_error("--truncate must be 0 or greater.")
    if display is None:
        display = get_config().list_display

    rows_value: int | None
    try:
        parsed_rows = int(rows)
        if parsed_rows < 0:
            raise ValueError
    except ValueError:
        exit_error("--rows must be an integer of 0 or greater.")
    rows_value = None if parsed_rows == 0 else parsed_rows

    total_count, max_idx = get_db().get_memo_stats(
        query, tag, exclude_tag, shortcuts_only, entry_type
    )
    total_pages = (total_count + per_page - 1) // per_page if total_count else 0

    if total_pages > 0 and page > total_pages:
        console.print(
            f"[yellow]Page {page} is out of range. Available pages: 1-{total_pages}.[/yellow]"
        )
        console.print(
            f"[dim]Total: {total_count} | Pages: {total_pages} | Max IDX: {max_idx}[/dim]"
        )
        raise typer.Exit(code=1)

    offset = (page - 1) * per_page
    memos = get_db().get_memos(
        query,
        tag,
        exclude_tag,
        shortcuts_only,
        limit=per_page,
        offset=offset,
        sort_by=sort_col,
        desc=desc,
        entry_type=entry_type,
    )
    if not memos:
        if query or tag or exclude_tag or shortcuts_only or entry_type:
            console.print("[yellow]No entries found.[/yellow]")
            console.print("[dim]Total: 0 | Pages: 0 | Max IDX: -[/dim]")
        else:
            console.print("[yellow]No entries yet.[/yellow]")
            console.print('[dim]Get started:[/dim] koda add "your command or note here"')
        return

    table = Table(box=None, header_style="bold magenta", expand=True)
    for col in columns:
        label, kwargs = COLUMN_DEFS[col]
        table.add_column(label, **kwargs)

    for memo in memos:
        content_cell = _build_content_cell(memo, display, rows_value, truncate)
        row_values = {
            "idx": str(memo.idx),
            "uid": memo.uid or "",
            "sc": memo.shortcut or "",
            "tags": memo.tags or "",
            "title": memo.title or "",
            "content": content_cell,
            "created_at": memo.created_at,
        }
        table.add_row(*[row_values[col] for col in columns])
    console.print(table)
    if display == "full":
        rows_text = "all"
        truncate_text = "off"
    else:
        rows_text = "0" if rows_value is None else str(rows_value)
        truncate_text = "off" if truncate == 0 else str(truncate)
    console.print(
        f"[dim]Total: {total_count} | Pages: {total_pages} | Max IDX: {max_idx} | "
        f"Rows: {rows_text} | Truncate: {truncate_text} | Display: {display}[/dim]"
    )
    if total_pages > 1 and page < total_pages:
        console.print(f"[dim]Page {page}/{total_pages} — next: koda l -p {page + 1}[/dim]")


def _resolve_type_filter(
    entry_type: str | None, lists_only: bool, templates_only: bool
) -> str | None:
    picked = [t for t, on in (("list", lists_only), ("template", templates_only)) if on]
    if entry_type is not None:
        entry_type = entry_type.strip() or None
        if entry_type:
            picked.append(entry_type)
    if len(picked) > 1:
        exit_error("Use only one of --type, --lists and --templates.")
    return picked[0] if picked else None


@app.command(name="list", rich_help_panel="Core")
def list_memos(
    ref: str | None = typer.Argument(
        None,
        help="If given, show that single entry (index or shortcut) instead of the table.",
        autocompletion=complete_ref,
    ),
    query: str | None = typer.Option(
        None, "--query", "-q", help="Substring match on memo body or title."
    ),
    tag: str | None = typer.Option(
        None, "--tag", "-t", help="Substring match on tags.", autocompletion=complete_tag
    ),
    exclude_tag: str | None = typer.Option(
        None,
        "--exclude-tag",
        "-T",
        help="Exclude entries whose tags include this substring.",
        autocompletion=complete_tag,
    ),
    shortcuts_only: bool = typer.Option(
        False, "--shortcuts", "-S", help="Show only entries that have a shortcut."
    ),
    entry_type: str | None = typer.Option(
        None,
        "--type",
        help="Exact match on the frontmatter `type` (e.g. list, template, song).",
        autocompletion=complete_type,
    ),
    lists_only: bool = typer.Option(False, "--lists", help="Same as --type list."),
    templates_only: bool = typer.Option(False, "--templates", help="Same as --type template."),
    per_page: int | None = typer.Option(
        None, "--per-page", "-l", help="Entries per page. [config: list.per_page]"
    ),
    page: int = typer.Option(1, "--page", "-p", min=1, help="1-based page number to display."),
    sort_by: str | None = typer.Option(
        None,
        "--sort-by",
        "-b",
        case_sensitive=False,
        help=SORT_HELP,
    ),
    desc: bool | None = typer.Option(
        None,
        "--desc/--asc",
        help="Sort order. [config: list.desc]",
    ),
    rows: str | None = typer.Option(
        None,
        "--rows",
        "-r",
        help="Content preview lines per entry (0 = all lines). [config: list.rows]",
    ),
    truncate: int | None = typer.Option(
        None,
        "--truncate",
        help="Max characters per content line (0 = no truncation). [config: list.truncate]",
    ),
    columns: str | None = typer.Option(
        None,
        "--columns",
        help=(
            "Comma-separated columns to display. idx is required. "
            f"Available: {', '.join(VALID_LIST_COLUMNS)}. [config: list.columns]"
        ),
    ),
    display: str | None = typer.Option(
        None,
        "--display",
        "-d",
        help=("Content column display mode: title, body, full, or both. [config: list.display]"),
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Output all matching entries as a JSON array (ignores paging)."
    ),
):
    """Show entries as a table with paging and sortable columns. Alias: `koda l`.

    `koda list <idx|shortcut>` is shorthand for `koda show <idx|shortcut>`.
    """
    if ref is not None:
        show(ref, json_output=json_output)
        return
    entry_type = _resolve_type_filter(entry_type, lists_only, templates_only)
    if json_output:
        _emit_list_json(query, tag, exclude_tag, shortcuts_only, sort_by, desc, entry_type)
        return
    parsed_columns: list[str] | None = None
    if columns is not None:
        parsed_columns = [c.strip() for c in columns.split(",") if c.strip()]
        _validate_list_columns(parsed_columns, "--columns")
    parsed_display: str | None = None
    if display is not None:
        parsed_display = display.strip().lower()
        if parsed_display not in DISPLAY_MODES:
            exit_error(f"Invalid --display {display!r}. Use one of: {', '.join(DISPLAY_MODES)}.")
    _list_memos_impl(
        query,
        tag,
        exclude_tag,
        shortcuts_only,
        per_page,
        page,
        sort_by,
        desc,
        rows,
        truncate,
        parsed_columns,
        parsed_display,
        entry_type,
    )


@app.command(rich_help_panel="Core")
def show(
    ref: str | None = typer.Argument(
        None, help="Entry index or shortcut (default: latest).", autocompletion=complete_ref
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Output the entry as a single JSON object."
    ),
):
    """Print one entry with index, uid, tags, and timestamps (Rich formatted). Alias: `koda s`.

    When no argument is given, this command also accepts one ref from stdin.
    """
    if ref is None:
        ref = single_stdin_ref("show")

    init_db()
    row = resolve_ref(ref)
    if json_output:
        sys.stdout.write(json.dumps(row.to_dict(), ensure_ascii=False, indent=2) + "\n")
        return
    print_memo(row)


@app.command(rich_help_panel="Core")
def raw(
    entry_refs: list[str] | None = typer.Argument(
        None,
        help=(
            "Entry index(es) or shortcut(s) (default: latest). "
            "Body only, for pipes and shell substitution."
        ),
        autocompletion=complete_ref,
    ),
    vars: list[str] | None = typer.Option(
        None,
        "--var",
        "-V",
        help=VAR_HELP,
    ),
):
    """Print memo body to stdout only (plain text, no Rich). Same as bare `koda <idx>`.

    Alias: `koda r`. When no argument is given, refs can also be passed from stdin.
    """
    refs: list[str | None] = list(entry_refs or _read_stdin_refs()) or [None]
    init_db()
    for ref in refs:
        emit_raw(ref, vars)


@app.command(rich_help_panel="Core")
def tag(
    indices: list[str] = typer.Argument(..., help="Entry indices or ranges (e.g. 1 3 5-8)."),
    tags: list[str] | None = typer.Option(
        None, "--tag", "-t", help="Tag(s) to add.", autocompletion=complete_tag
    ),
    untag: list[str] | None = typer.Option(
        None, "--untag", "-T", help="Tag(s) to remove.", autocompletion=complete_tag
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", "-n", help="Show what would change without modifying the database."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress the success message."),
):
    """Add or remove tags on one or more entries. Supports ranges (e.g. 2-5). Alias: `koda t`."""
    if not tags and not untag:
        exit_error("Specify at least one of -t/--tag (add) or -T/--untag (remove).")

    init_db()
    idx_list = parse_indices(indices)
    add_list = parse_tag_args(tags)
    remove_list = parse_tag_args(untag)
    entries_dir = get_entries_dir()
    now = now_str()

    updated = 0
    added_count = 0
    removed_count = 0
    for idx in idx_list:
        row = get_db().get_memo_by_idx(idx)
        if row is None:
            console.print(f"[yellow]No entry at index {idx}, skipping.[/yellow]")
            continue
        current = [t for t in (row.tags or "").split(TAG_SEPARATOR) if t.strip()]
        removed = [t for t in current if t in remove_list]
        kept = [t for t in current if t not in remove_list]
        added = [t for t in add_list if t not in kept]
        new_tags = kept + added
        if new_tags == current:
            continue
        if not dry_run:
            path = entry_file(row)
            if path is None or not path.exists():
                console.print(f"[yellow]No file for index {idx}, skipping.[/yellow]")
                continue
            entry = read_entry(path)
            entry.tags = TAG_SEPARATOR.join(new_tags)
            entry.modified_at = now
            write_entry(entries_dir, entry, path=path)
            sync_path(get_db(), entries_dir, path, blessed=False)
        updated += 1
        added_count += len(added)
        removed_count += len(removed)

    if quiet:
        return
    verb = "Would update" if dry_run else "Updated"
    color = "cyan" if dry_run else "green"
    console.print(
        f"[{color}]{verb} {entries(updated)} "
        f"(added {plural(added_count, 'tag')}, removed {plural(removed_count, 'tag')}).[/{color}]"
    )
