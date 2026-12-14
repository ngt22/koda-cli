"""Shell-completion callbacks (``autocompletion=`` on typer params; ``KodaGroup`` for bare refs).

Completion runs on every TAB, so failures return no candidates instead of printing errors.
"""

import contextlib
import io
import re
from collections.abc import Iterator

try:
    from typer._click import Context  # typer >= 0.26 vendors click
except ImportError:
    from click import Context

from rich.cells import cell_len, set_cell_size
from rich.markup import escape

from .cmd_helpers.display import first_line
from .config import ALL_KEYS, key_choices
from .constants import TAG_SEPARATOR
from .reconcile import reconcile_all
from .runtime import get_db, get_entries_dir, get_vault
from .templates import builtin_names, load_builtin

Candidate = tuple[str, str]

HELP_CELLS = 40  # typer renders help through rich, which wraps at the terminal width


def _describe(text: str) -> str:
    """One short line typer can quote: a trailing ``\\`` or a wrapped line breaks zsh's list."""
    line = re.sub(r"\s+", " ", text.replace("\\", "")).strip()
    if cell_len(line) > HELP_CELLS:
        line = set_cell_size(line, HELP_CELLS - 1) + "…"
    return escape(line)


def _rows(sql: str, params: tuple = ()) -> list[tuple]:
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            if not get_vault().exists():
                return []
            db = get_db()
            db.init_db()
            reconcile_all(db, get_entries_dir())
            with db.connection() as conn:
                return conn.execute(sql, params).fetchall()
    except (Exception, SystemExit):
        return []


def shortcut_candidates(entry_type: str | None = None) -> list[Candidate]:
    sql = "SELECT shortcut, title, content FROM memos WHERE shortcut IS NOT NULL AND shortcut != ''"
    params: tuple = ()
    if entry_type is not None:
        sql += " AND json_extract(props, '$.type') = ?"
        params = (entry_type,)
    rows = _rows(sql + " ORDER BY shortcut", params)
    return [
        (shortcut, _describe(title or first_line(content))) for shortcut, title, content in rows
    ]


def tag_names() -> list[str]:
    tags: set[str] = set()
    for (raw,) in _rows("SELECT tags FROM memos WHERE tags IS NOT NULL AND tags != ''"):
        tags.update(t.strip() for t in raw.split(TAG_SEPARATOR) if t.strip())
    return sorted(tags)


def type_names() -> list[str]:
    rows = _rows(
        "SELECT DISTINCT json_extract(props, '$.type') FROM memos "
        "WHERE json_extract(props, '$.type') IS NOT NULL"
    )
    return sorted({str(t) for (t,) in rows})


def _filter(items, incomplete: str) -> Iterator:
    for item in items:
        value = item[0] if isinstance(item, tuple) else item
        if value.startswith(incomplete):
            yield item


def complete_ref(incomplete: str) -> list[Candidate]:
    return list(_filter(shortcut_candidates(), incomplete))


def _builtin_templates() -> list[Candidate]:
    out = []
    for name in builtin_names():
        try:
            tpl = load_builtin(name)
        except Exception:
            continue
        out.append((name, _describe(tpl.title or "") if tpl else ""))
    return out


def complete_template(incomplete: str) -> list[Candidate]:
    """Vault templates, then the built-ins they do not shadow (as `koda list --templates`)."""
    found = shortcut_candidates("template")
    names = {name for name, _ in found}
    found += [c for c in _builtin_templates() if c[0] not in names]
    return list(_filter(found, incomplete))


def complete_tag(incomplete: str) -> list[str]:
    """Completes the last item of a comma-separated value (``-t dev,o<TAB>``)."""
    head, sep, last = incomplete.rpartition(TAG_SEPARATOR)
    prefix = head + sep
    taken = set(head.split(TAG_SEPARATOR)) if sep else set()
    return [prefix + t for t in tag_names() if t.startswith(last) and t not in taken]


def complete_type(incomplete: str) -> list[str]:
    return list(_filter(type_names(), incomplete))


def complete_config_key(incomplete: str) -> list[str]:
    """Config item names for `koda config get/set/unset <TAB>`."""
    return list(_filter(ALL_KEYS, incomplete))


def complete_config_value(ctx: Context, incomplete: str) -> list[str]:
    """Values for the key already typed: `koda config set <key> <TAB>`."""
    key = ctx.params.get("key") if ctx is not None else None
    if not isinstance(key, str):
        return []
    return list(_filter(key_choices(key), incomplete))
