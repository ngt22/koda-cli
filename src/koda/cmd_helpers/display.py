"""Rich display helpers. User content is always appended as Text, never as markup."""

from typing import Any

from rich.text import Text

from ..cli_utils import console
from ..models import MemoRow


def first_line(content: str | None) -> str:
    return ((content or "").splitlines() or [""])[0]


def _ordered_props(props: dict[str, Any]) -> list[tuple[str, Any]]:
    """``type`` first, then the rest in file order."""
    return sorted(props.items(), key=lambda kv: kv[0] != "type")


def _format_prop(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return "" if value is None else str(value)


def print_memo(row: MemoRow) -> None:
    header = Text("\nIDX: ", style="bold cyan")
    header.append(str(row.idx), style="bold cyan")
    header.append(f" ({row.uid})")
    if row.shortcut:
        header.append(" | SC: ")
        header.append(row.shortcut, style="bold green")
    header.append(f" | created: {row.created_at}")
    if row.modified_at and row.modified_at != row.created_at:
        header.append(f" | modified: {row.modified_at}")
    if row.source == "remote":
        header.append(" | source: remote", style="yellow")
    console.print(header)
    if row.title:
        console.print(Text.assemble(("Title: ", "bold"), row.title))
    if row.description:
        console.print(Text.assemble(("Description: ", "bold"), row.description))
    details = Text()
    details.append("Tags: ")
    details.append(str(row.tags), style="magenta")
    for key, value in _ordered_props(row.props):
        details.append(f"\n{key[:1].upper()}{key[1:]}: ")
        details.append(_format_prop(value))
    details.append("\n" + "-" * 20 + "\n")
    details.append(str(row.content))
    console.print(details)
