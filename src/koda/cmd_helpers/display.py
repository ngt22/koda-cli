"""Rich display helpers. User content is always appended as Text, never as markup."""

from rich.text import Text

from ..cli_utils import console
from ..models import MemoRow


def first_line(content: str | None) -> str:
    return ((content or "").splitlines() or [""])[0]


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
    details = Text()
    details.append("Tags: ")
    details.append(str(row.tags), style="magenta")
    details.append("\n" + "-" * 20 + "\n")
    details.append(str(row.content))
    console.print(details)
