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
from ..completion import complete_ref, complete_tag, complete_template, complete_type
from ..config import (
    ALL_PROPS_TOKEN,
    COLUMN_DEFS,
    DISPLAY_MODES,
    PROPS_COLUMN_KWARGS,
    VALID_LIST_COLUMNS,
)
from ..constants import TAG_SEPARATOR
from ..main import RESERVED_SHORTCUTS, SORT_HELP, VAR_HELP, app
from ..md_store import MdEntry, read_entry, render_md, write_entry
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
from ..templates import (
    TEMPLATE_TYPE,
    Field,
    Template,
    TemplateError,
    builtin_names,
    builtin_values,
    load_builtin,
    missing_required,
    normalize_value,
    render,
    template_from_row,
)


def _write_new_entry(
    content: str,
    tags: str,
    shortcut: str | None,
    title: str | None,
    description: str | None = None,
    trusted: bool = True,
    extra: dict | None = None,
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
        extra=extra or {},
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
    _report_saved(entry, quiet, print_uid, print_idx)


def _report_saved(entry: MdEntry, quiet: bool, print_uid: bool, print_idx: bool) -> None:
    assert entry.uid is not None
    if print_uid:
        sys.stdout.write(entry.uid + "\n")
    if print_idx:
        sys.stdout.write(str(entry.idx) + "\n")
    if not quiet:
        meta = f" | tags: {entry.tags}" if entry.tags else ""
        meta += f" | sc=[bold green]{entry.shortcut}[/bold green]" if entry.shortcut else ""
        meta += f" | title: {entry.title}" if entry.title else ""
        console.print(f"[green]Saved [{entry.idx}] ({entry.uid}){meta}[/green]")


def resolve_template(name: str) -> Template:
    """Vault entry (shortcut or idx) first, then the built-in of that name."""
    db = get_db()
    row = db.get_memo_by_idx(int(name)) if name.isdigit() else db.get_memo_by_shortcut(name)
    try:
        if row is not None:
            return template_from_row(row, name)
        tpl = load_builtin(name)
    except TemplateError as e:
        exit_error(str(e))
    if tpl is None:
        exit_error(
            f"No template {name!r}. Built-in: {', '.join(builtin_names())}. "
            "See `koda list --templates`.",
            code=ExitCode.NOT_FOUND,
        )
    return tpl


def _parse_template_vars(tpl: Template, vars: list[str] | None) -> dict[str, str]:
    known = {f.key: f for f in tpl.fields}
    values: dict[str, str] = {}
    for spec in vars or []:
        m = re.match(r"^(\w+)=(.*)$", spec.strip(), re.DOTALL)
        if not m:
            exit_error(f"--from takes -V KEY=VALUE (got {spec!r}).")
        key, value = m.group(1), m.group(2)
        if key not in known:
            exit_error(f"Template {tpl.name!r} has no field {key!r}. Fields: {', '.join(known)}.")
        try:
            values[key] = normalize_value(known[key], value)
        except TemplateError as e:
            exit_error(str(e))
    return values


EDITOR_COMMAND = ":e"


def _prompt(text: str) -> str:
    try:
        return input(text)
    except (EOFError, KeyboardInterrupt):
        console.print()
        exit_error("Aborted.")


def _edit_text(initial: str) -> str:
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as tf:
        tf.write(initial)
        temp_path = tf.name
    try:
        launch_editor(temp_path)
        return Path(temp_path).read_text()
    finally:
        Path(temp_path).unlink(missing_ok=True)


def _ask_lines(fld: Field) -> tuple[str, bool]:
    """Read lines until an empty one; ``:e`` on the first line opens $EDITOR instead."""
    default = " [Enter keeps the default]" if fld.default else ""
    console.print(
        f"[bold]{fld.ask}[/bold] [dim](one per line, empty line to finish, "
        f"{EDITOR_COMMAND} for $EDITOR){default}[/dim]"
    )
    marker = "  - " if fld.kind == "checklist" else "  "
    lines: list[str] = []
    while line := _prompt(marker):
        if not lines and line.strip() == EDITOR_COMMAND:
            return _edit_text(fld.default or ""), True
        lines.append(line)
    if not lines and fld.default:
        return fld.default, False
    return "\n".join(lines), False


def _ask_field(fld: Field) -> str:
    """Prompt on the terminal; multiline/checklist read lines inline (or $EDITOR via ``:e``)."""
    while True:
        used_editor = False
        if fld.kind in ("multiline", "checklist"):
            raw, used_editor = _ask_lines(fld)
        else:
            hint = f" ({'/'.join(fld.choices)})" if fld.choices else ""
            default = f" [{fld.default}]" if fld.default else ""
            raw = _prompt(f"{fld.ask}{hint}{default}: ")
            if not raw.strip() and fld.default:
                raw = fld.default
        try:
            value = normalize_value(fld, raw)
        except TemplateError as e:
            console.print(f"[yellow]{e}[/yellow]")
            continue
        if fld.required and not value:
            if used_editor:
                exit_error(f"Aborted: {fld.key} is required and was left empty.")
            console.print(f"[yellow]{fld.key} is required (Ctrl-C to abort).[/yellow]")
            continue
        return value


def _add_from_template(
    name: str,
    vars: list[str] | None,
    tag: list[str] | None,
    shortcut: str | None,
    title: str | None,
    description: str | None,
    dry_run: bool,
    quiet: bool,
    print_uid: bool,
    print_idx: bool,
) -> None:
    init_db()
    tpl = resolve_template(name)
    values = _parse_template_vars(tpl, vars)
    interactive = sys.stdin.isatty()
    for fld in tpl.fields:
        if fld.key in values:
            continue
        if interactive:
            values[fld.key] = _ask_field(fld)
        else:
            values[fld.key] = normalize_value(fld, fld.default or "")
    missing = missing_required(tpl, values)
    if missing:
        exit_error(
            f"Missing required field(s) for {tpl.name!r}: {', '.join(missing)}. "
            "Pass them with -V KEY=VALUE."
        )
    entry = render(
        tpl, {**builtin_values(), **values}, empty_props=get_config().templates_empty_props
    )
    extra_tags = parse_tag_args(tag)
    if extra_tags:
        current = [t for t in entry.tags.split(TAG_SEPARATOR) if t]
        entry.tags = TAG_SEPARATOR.join(dict.fromkeys(current + extra_tags))
    entry.shortcut = _validate_shortcut(shortcut) if shortcut is not None else entry.shortcut
    entry.title = _validate_title(title) if title is not None else entry.title
    if description is not None:
        entry.description = description
    if not entry.content.strip():
        exit_error(f"Template {tpl.name!r} produced an empty body; nothing saved.")
    if dry_run:
        text = render_md(entry)
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return
    _validate_shortcut(entry.shortcut)
    if entry.shortcut and get_db().get_memo_by_shortcut(entry.shortcut) is not None:
        exit_error(f"Shortcut {entry.shortcut!r} is already in use. Override it with -s.")
    saved = _write_new_entry(
        entry.content,
        entry.tags,
        entry.shortcut,
        entry.title,
        entry.description,
        extra=entry.extra,
    )
    _report_saved(saved, quiet, print_uid, print_idx)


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
    from_template: str | None = typer.Option(
        None,
        "--from",
        help="Fill a template (shortcut, idx or built-in name) and save the result. "
        "See `koda list --templates`.",
        autocompletion=complete_template,
    ),
    vars: list[str] | None = typer.Option(
        None, "--var", "-V", help="With --from: KEY=VALUE answers a field without asking."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", "-n", help="With --from: print the entry instead of saving it."
    ),
):
    """Create an entry from arguments, stdin, your editor, or a template. Alias: `koda a`.

    `--from <template>` asks each field in turn (or takes them from -V KEY=VALUE when
    there is no terminal) and saves the filled-in result as a new entry.
    """
    if from_template is not None:
        if text:
            exit_error("--from does not take text arguments; answer fields with -V KEY=VALUE.")
        _add_from_template(
            from_template,
            vars,
            tag,
            shortcut,
            title,
            description,
            dry_run,
            quiet,
            print_uid,
            print_idx,
        )
        return
    if vars or dry_run:
        exit_error("-V and -n are only used with --from.")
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


def _copy_builtin_template(name: str) -> None:
    """Copy a built-in template into the vault (shortcut = its name) so it can be edited."""
    tpl = load_builtin(name)
    if tpl is None:
        return
    _write_new_entry(tpl.body, "", name, tpl.title, tpl.description, extra=dict(tpl.entry.extra))
    console.print(f"[dim]Copied built-in template {name!r} into the vault.[/dim]")


@app.command(rich_help_panel="Core")
def edit(
    ref: str | None = typer.Argument(
        None, help="Entry index or shortcut to edit (default: latest).", autocompletion=complete_ref
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress the success message."),
):
    """Open the entry's ``.md`` in $EDITOR; saving marks it reviewed (trusted). Alias: `koda e`."""
    init_db()
    if ref is not None and not ref.isdigit() and get_db().get_memo_by_shortcut(ref) is None:
        _copy_builtin_template(ref)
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
    data = [r.to_dict() for r in rows]
    if entry_type == TEMPLATE_TYPE and not (query or tag or exclude_tag or shortcuts_only):
        data += [_builtin_template_dict(t) for t in _unshadowed_builtins()]
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _unshadowed_builtins() -> list[Template]:
    """Built-in templates whose name no vault shortcut overrides, in display order."""
    db = get_db()
    out = []
    for name in builtin_names():
        if db.get_memo_by_shortcut(name) is None:
            tpl = load_builtin(name)
            if tpl is not None:
                out.append(tpl)
    return out


def _builtin_template_dict(tpl: Template) -> dict:
    return {
        "uid": None,
        "idx": None,
        "content": tpl.body,
        "tags": [],
        "shortcut": tpl.name,
        "created_at": None,
        "modified_at": None,
        "source": "builtin",
        "title": tpl.title,
        "description": tpl.description,
        "props": tpl.entry.extra,
    }


def _print_builtin_templates() -> None:
    builtins = _unshadowed_builtins()
    if not builtins:
        return
    table = Table(box=None, header_style="bold magenta", title="Built-in templates")
    table.add_column("Name", style="bold green", no_wrap=True)
    table.add_column("Title")
    table.add_column("Description", style="dim")
    for tpl in builtins:
        table.add_row(tpl.name, tpl.title or "", tpl.description or "")
    console.print(table)
    console.print("[dim]Use: koda a --from <name> · customize: koda e <name>[/dim]")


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


def _format_prop_value(value: object) -> str:
    """Render a frontmatter value for a props column; ``-`` when unset."""
    if value is None or value == "":
        return "-"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value) or "-"
    return str(value)


def _expand_all_props_token(
    columns: list[str],
    query: str | None,
    tag: str | None,
    exclude_tag: str | None,
    shortcuts_only: bool,
    entry_type: str | None,
) -> list[str]:
    """Replace the ``*`` sentinel with the frontmatter keys actually in use.

    The keys are scanned from the matched entries, so unknown prop names are
    picked up without being listed up front. ``type`` is dropped when it is the
    active filter (it would be a constant column); explicit columns keep their
    position and are not duplicated by the expansion.
    """
    prop_keys = get_db().get_prop_keys(query, tag, exclude_tag, shortcuts_only, entry_type)
    if entry_type and "type" in prop_keys:
        prop_keys = [k for k in prop_keys if k != "type"]
    seen = set(columns)
    result: list[str] = []
    for col in columns:
        if col == ALL_PROPS_TOKEN:
            for key in prop_keys:
                if key not in seen:
                    seen.add(key)
                    result.append(key)
        else:
            result.append(col)
    return result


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
    if ALL_PROPS_TOKEN in columns:
        columns = _expand_all_props_token(
            columns, query, tag, exclude_tag, shortcuts_only, entry_type
        )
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
        if col in COLUMN_DEFS:
            label, kwargs = COLUMN_DEFS[col]
        else:  # a frontmatter key; built-in names win on collision
            label, kwargs = col, dict(PROPS_COLUMN_KWARGS)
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
        row: list[str | Text | None] = []
        for col in columns:
            if col in row_values:
                row.append(row_values[col])
            else:
                row.append(_format_prop_value(memo.props.get(col)))
        table.add_row(*row)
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
            f"Built-ins: {', '.join(VALID_LIST_COLUMNS)}, or any frontmatter key "
            f"(e.g. author); '{ALL_PROPS_TOKEN}' expands to all frontmatter keys in use. "
            "[config: list.columns]"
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
    if entry_type == TEMPLATE_TYPE and not (query or tag or exclude_tag or shortcuts_only):
        _print_builtin_templates()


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
