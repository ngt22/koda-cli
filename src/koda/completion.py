"""Shell-completion callbacks (``autocompletion=`` on typer params; ``KodaGroup`` for bare refs).

Completion runs on every TAB, so failures return no candidates instead of printing errors.
"""

import contextlib
import io
from collections.abc import Callable, Iterator

from .cmd_helpers.display import first_line
from .constants import TAG_SEPARATOR
from .reconcile import reconcile_all
from .runtime import get_db, get_entries_dir, get_vault

Candidate = tuple[str, str]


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
    return [(shortcut, title or first_line(content)) for shortcut, title, content in rows]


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


def complete_template(
    incomplete: str, extra: Callable[[], list[Candidate]] | None = None
) -> list[Candidate]:
    """Vault templates; ``extra`` adds bundled ones (vault names win on conflict)."""
    found = shortcut_candidates("template")
    names = {name for name, _ in found}
    if extra is not None:
        found += [c for c in extra() if c[0] not in names]
    return sorted(_filter(found, incomplete))


def complete_tag(incomplete: str) -> list[str]:
    """Completes the last item of a comma-separated value (``-t dev,o<TAB>``)."""
    head, sep, last = incomplete.rpartition(TAG_SEPARATOR)
    prefix = head + sep
    taken = set(head.split(TAG_SEPARATOR)) if sep else set()
    return [prefix + t for t in tag_names() if t.startswith(last) and t not in taken]


def complete_type(incomplete: str) -> list[str]:
    return list(_filter(type_names(), incomplete))
