"""Frontmatter keys koda does not manage (``props``): cache, show, --json, cache upgrade."""

import json
import sqlite3

from _helpers import put_entry

import koda.runtime as runtime
from koda import reconcile
from koda.commands import memo
from koda.db import MemoDatabase

_SONG = {
    "type": "song",
    "artist": "Some Artist",
    "released": "2025-04-01",
    "genres": ["pop", "rock"],
}


def _song():
    return put_entry("la la la", idx=1, title="Some Artist - Some Song", tags="music", extra=_SONG)


def test_props_reach_the_cache_in_file_order(db):
    row = _song()
    assert row.props == _SONG
    assert list(row.props) == ["type", "artist", "released", "genres"]


def test_entry_without_props_has_empty_dict(db):
    assert put_entry("plain", idx=0).props == {}


def test_show_json_includes_props(db, capsys):
    _song()
    memo.show(ref="1", json_output=True)
    assert json.loads(capsys.readouterr().out)["props"] == _SONG


def test_list_json_includes_props(db, capsys):
    _song()
    put_entry("plain", idx=0)
    memo._emit_list_json(None, None, None, False, None, None)
    data = json.loads(capsys.readouterr().out)
    assert [d["props"] for d in data] == [{}, _SONG]


def test_show_prints_type_first_then_props_and_description(db, capsys):
    put_entry(
        "body",
        idx=2,
        description="One-line summary",
        extra={"artist": "Some Artist", "type": "song", "genres": ["pop", "rock"]},
    )
    memo.show(ref="2", json_output=False)
    out = capsys.readouterr().out
    assert "Description: One-line summary" in out
    lines = out.splitlines()
    tags_at = next(i for i, line in enumerate(lines) if line.startswith("Tags:"))
    assert lines[tags_at + 1 : tags_at + 4] == [
        "Type: song",
        "Artist: Some Artist",
        "Genres: pop, rock",
    ]


def test_v1_cache_upgrades_in_place_and_keeps_trust(db):
    row = _song()
    assert row.source == "local"
    path = runtime.get_db().path
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE memos DROP COLUMN props")
        conn.execute("PRAGMA user_version = 1")
    upgraded = MemoDatabase(path=path)
    upgraded.init_db()
    reconcile.reconcile_all(upgraded, runtime.get_entries_dir())
    again = upgraded.get_memo_by_uid(row.uid)
    assert again.props == _SONG
    assert again.source == "local"
