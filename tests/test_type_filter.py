"""`koda list --type / --lists / --templates`: exact match on the frontmatter `type`."""

import json

import pytest
import typer
from _helpers import put_entry

from koda.commands import memo


@pytest.fixture
def seeded(db):
    put_entry("- [ ] milk", idx=0, title="Groceries", extra={"type": "list"})
    put_entry("Host ${host}", idx=1, title="SSH host", extra={"type": "template"})
    put_entry("la la la", idx=2, title="A song", extra={"type": "song"})
    put_entry("plain", idx=3, title="Plain")
    put_entry("x", idx=4, title="Listing", extra={"type": "listing"})
    return db


def _json_titles(entry_type, capsys):
    memo._emit_list_json(None, None, None, False, None, None, entry_type)
    return [d["title"] for d in json.loads(capsys.readouterr().out)]


def test_type_is_exact_match(seeded, capsys):
    assert _json_titles("list", capsys) == ["Groceries"]
    assert _json_titles("template", capsys)[0] == "SSH host"  # built-ins follow
    assert _json_titles("song", capsys) == ["A song"]


def test_no_type_lists_everything(seeded, capsys):
    assert len(_json_titles(None, capsys)) == 5


def test_stats_follow_type_filter(seeded):
    assert seeded.get_memo_stats(entry_type="list") == (1, 0)


def test_table_shows_only_matching_type(seeded, capsys):
    memo._list_memos_impl(entry_type="template")
    out = capsys.readouterr().out
    assert "SSH host" in out
    assert "Groceries" not in out
    assert "Total: 1" in out


def test_table_no_match_says_not_found(seeded, capsys):
    memo._list_memos_impl(entry_type="movie")
    assert "No entries found." in capsys.readouterr().out


@pytest.mark.parametrize(
    ("entry_type", "lists", "templates", "expected"),
    [
        (None, False, False, None),
        (None, True, False, "list"),
        (None, False, True, "template"),
        ("song", False, False, "song"),
        ("  ", False, False, None),
    ],
)
def test_resolve_type_filter(entry_type, lists, templates, expected):
    assert memo._resolve_type_filter(entry_type, lists, templates) == expected


@pytest.mark.parametrize(
    ("entry_type", "lists", "templates"),
    [(None, True, True), ("song", True, False), ("list", False, True)],
)
def test_resolve_type_filter_rejects_combinations(entry_type, lists, templates):
    with pytest.raises((SystemExit, typer.Exit)):
        memo._resolve_type_filter(entry_type, lists, templates)
