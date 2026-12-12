"""Store management: reindex."""

from ..cli_utils import entries
from ..main import app
from ..reconcile import reconcile_all
from ..runtime import console, get_db, get_entries_dir


@app.command(rich_help_panel="Data")
def reindex():
    """Rebuild the cache by re-parsing every ``.md`` (trust state is kept)."""
    get_db().init_db()
    reconcile_all(get_db(), get_entries_dir(), force=True)
    total = get_db().get_memo_stats()[0]
    console.print(f"[green]Reindexed {entries(total)}.[/green]")
