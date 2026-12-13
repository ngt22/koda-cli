"""Templates: entries with ``type: template`` that ask for values and save a filled-in entry.

A template is an ordinary ``.md`` entry (or a built-in file shipped in
``koda/builtin_templates``). Its frontmatter holds ``fields`` (what to ask) and
``output`` (frontmatter of the new entry); its body uses ``${key}`` placeholders.
Only declared keys (plus ``_date`` / ``_now``) are substituted, so other
``${VAR}`` placeholders survive for a later ``koda x -V``.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from importlib import resources
from typing import Any

from .constants import DATETIME_FMT, TAG_SEPARATOR
from .md_store import MdEntry, parse_md
from .models import MemoRow

TEMPLATE_TYPE = "template"
FIELD_KINDS = ("text", "multiline", "checklist", "date", "choice")
BUILTIN_VARS = ("_date", "_now")
_PLACEHOLDER_RE = re.compile(r"\$\{(\w+)\}")
_KEY_RE = re.compile(r"^\w+$")

# Display order of the built-ins: todo, development, everyday.
BUILTIN_ORDER = (
    "todo",
    "ssh-host",
    "systemd-unit",
    "compose-service",
    "cron",
    "issue",
    "pr",
    "commit",
    "prompt",
    "daily",
    "meeting",
    "journal",
    "workout",
    "travel",
    "recipe",
    "song",
    "movie",
    "book",
)


class TemplateError(ValueError):
    pass


@dataclass(frozen=True)
class Field:
    key: str
    ask: str
    default: str | None = None
    required: bool = False
    kind: str = "text"
    choices: tuple[str, ...] = ()


@dataclass
class Template:
    name: str
    title: str | None
    description: str | None
    body: str
    fields: list[Field]
    output: dict[str, Any]
    builtin: bool
    entry: MdEntry = field(repr=False, default_factory=MdEntry)


def _parse_field(raw: Any) -> Field:
    if not isinstance(raw, dict) or not isinstance(raw.get("key"), str):
        raise TemplateError(f"Each field needs a string `key`: {raw!r}")
    key = raw["key"]
    if not _KEY_RE.match(key) or key in BUILTIN_VARS:
        raise TemplateError(f"Invalid field key {key!r} (letters, digits and _ only).")
    kind = str(raw.get("kind", "text"))
    if kind not in FIELD_KINDS:
        raise TemplateError(f"Field {key!r}: kind must be one of {', '.join(FIELD_KINDS)}.")
    choices = tuple(str(c) for c in raw.get("choices") or ())
    if kind == "choice" and not choices:
        raise TemplateError(f"Field {key!r}: kind choice needs `choices`.")
    default = raw.get("default")
    return Field(
        key=key,
        ask=str(raw.get("ask") or key),
        default=None if default is None else str(default),
        required=bool(raw.get("required", False)),
        kind=kind,
        choices=choices,
    )


def template_from_entry(entry: MdEntry, name: str, builtin: bool) -> Template:
    extra = entry.extra
    if extra.get("type") != TEMPLATE_TYPE:
        raise TemplateError(
            f"{name!r} is not a template (its frontmatter has no `type: template`)."
        )
    raw_fields = extra.get("fields") or []
    if not isinstance(raw_fields, list):
        raise TemplateError(f"Template {name!r}: `fields` must be a list.")
    fields = [_parse_field(f) for f in raw_fields]
    keys = [f.key for f in fields]
    if len(set(keys)) != len(keys):
        raise TemplateError(f"Template {name!r}: duplicate field keys.")
    output = extra.get("output") or {}
    if not isinstance(output, dict):
        raise TemplateError(f"Template {name!r}: `output` must be a mapping.")
    return Template(
        name=name,
        title=entry.title,
        description=entry.description,
        body=entry.content or "",
        fields=fields,
        output=output,
        builtin=builtin,
        entry=entry,
    )


def template_from_row(row: MemoRow, name: str) -> Template:
    entry = MdEntry(
        content=row.content or "",
        title=row.title,
        description=row.description,
        extra=dict(row.props),
    )
    return template_from_entry(entry, name, builtin=False)


def _builtin_dir():
    return resources.files("koda").joinpath("builtin_templates")


def builtin_names() -> list[str]:
    present = {p.name[:-3] for p in _builtin_dir().iterdir() if p.name.endswith(".md")}
    ordered = [n for n in BUILTIN_ORDER if n in present]
    return ordered + sorted(present - set(ordered))


def builtin_text(name: str) -> str | None:
    path = _builtin_dir().joinpath(f"{name}.md")
    return path.read_text(encoding="utf-8") if path.is_file() else None


def load_builtin(name: str) -> Template | None:
    text = builtin_text(name)
    if text is None:
        return None
    return template_from_entry(parse_md(text), name, builtin=True)


def builtin_values(now: datetime | None = None) -> dict[str, str]:
    now = now or datetime.now()
    return {"_date": now.strftime("%Y-%m-%d"), "_now": now.strftime(DATETIME_FMT)}


def normalize_value(fld: Field, value: str, now: datetime | None = None) -> str:
    """Validate and normalize one answer. Raises TemplateError on a bad value."""
    value = value.strip("\n") if fld.kind in ("multiline", "checklist") else value.strip()
    if fld.kind == "date" and value.lower() == "today":
        return (now or datetime.now()).strftime("%Y-%m-%d")
    if fld.kind == "choice" and value and value not in fld.choices:
        raise TemplateError(f"{fld.key}: choose one of {', '.join(fld.choices)} (got {value!r}).")
    if fld.kind == "checklist":
        lines = [ln.strip() for ln in value.splitlines() if ln.strip()]
        return "\n".join(ln if ln.startswith("- ") else f"- [ ] {ln}" for ln in lines)
    return value


def missing_required(tpl: Template, values: dict[str, str]) -> list[str]:
    return [f.key for f in tpl.fields if f.required and not values.get(f.key)]


def substitute(text: str, values: dict[str, str], drop_empty_lines: bool = False) -> str:
    """Replace ``${key}`` for keys in ``values`` only. With ``drop_empty_lines``, a line whose
    placeholders are all known and all empty is removed (e.g. an unset ``ProxyJump``)."""

    def repl(m: re.Match) -> str:
        return values[m.group(1)] if m.group(1) in values else m.group(0)

    if not drop_empty_lines:
        return _PLACEHOLDER_RE.sub(repl, text)
    out = []
    for line in text.split("\n"):
        keys = _PLACEHOLDER_RE.findall(line)
        if keys and all(k in values and not values[k] for k in keys):
            continue
        out.append(_PLACEHOLDER_RE.sub(repl, line))
    return "\n".join(out)


def _str_or_none(value: Any, values: dict[str, str]) -> str | None:
    if value is None:
        return None
    text = substitute(str(value), values).strip()
    return text or None


def render(tpl: Template, values: dict[str, str], empty_props: bool = False) -> MdEntry:
    """Build the new entry (no uid/idx yet) from a template and complete ``values``.

    With ``empty_props``, every key listed in ``output.props`` is written even when
    the answer is empty (``key: ''``), so the slot exists for a later fill-in."""
    out = tpl.output
    body = substitute(tpl.body, values, drop_empty_lines=True).strip("\n")
    tags_raw = out.get("tags") or []
    if isinstance(tags_raw, str):
        tags_raw = tags_raw.split(",")
    tags = [t for t in (_str_or_none(t, values) for t in tags_raw) if t]
    extra: dict[str, Any] = {}
    if out.get("type"):
        extra["type"] = str(out["type"])
    for key in out.get("props") or []:
        if values.get(key):
            extra[key] = values[key]
        elif empty_props:
            extra[key] = ""
    return MdEntry(
        content=body,
        title=_str_or_none(out.get("title"), values),
        shortcut=_str_or_none(out.get("shortcut"), values),
        description=_str_or_none(out.get("description"), values),
        tags=TAG_SEPARATOR.join(dict.fromkeys(tags)),
        extra=extra,
    )
