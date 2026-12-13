"""`koda list --columns` with frontmatter (props) keys as columns."""

import pytest
import typer
from _helpers import put_entry

from koda.commands import memo
from koda.config import ConfigManager, ValidationError
from koda.runtime import console as runtime_console


@pytest.fixture
def books(db):
    put_entry(
        "A spice must flow",
        idx=0,
        title="Dune",
        extra={"type": "book", "author": "Herbert", "rating": 5},
    )
    put_entry(
        "The matrix in your skull",
        idx=1,
        title="Neuromancer",
        extra={"type": "book", "author": "Gibson", "rating": 4},
    )
    put_entry("No author or rating", idx=2, title="Stranger", extra={"type": "book"})
    return db


# ── props columns in the table ────────────────────────────────────────────────


def test_props_columns_render_with_type_filter(books, capsys):
    memo._list_memos_impl(entry_type="book", columns=["idx", "title", "author", "rating"])
    out = capsys.readouterr().out
    assert "author" in out and "rating" in out  # column headers (key name as-is)
    assert "Herbert" in out and "Gibson" in out
    assert "5" in out and "4" in out
    assert "Stranger" in out  # the third book is listed too


def test_missing_prop_shows_placeholder(books, capsys):
    memo._list_memos_impl(entry_type="book", columns=["idx", "title", "author"])
    out = capsys.readouterr().out
    # box=None renders no rule characters, so the only "-" is the placeholder.
    assert out.count("-") == 1


def test_builtin_name_wins_over_prop(books, capsys):
    # `sc` is a built-in column; a same-named frontmatter key must not shadow it.
    put_entry("collision", idx=3, title="Collision", extra={"type": "book", "sc": "shadow"})
    memo._list_memos_impl(entry_type="book", columns=["idx", "title", "sc"])
    out = capsys.readouterr().out
    assert "shadow" not in out


def test_long_prop_value_is_truncated(books, capsys, monkeypatch):
    put_entry(
        "long",
        idx=4,
        title="Long",
        extra={"type": "book", "author": "x" * 60},
    )
    # A narrow console forces the fixed-width column to truncate its overflow.
    monkeypatch.setattr(runtime_console, "width", 40)
    memo._list_memos_impl(entry_type="book", columns=["idx", "author"])
    out = capsys.readouterr().out
    assert "\u2026" in out  # Rich truncates overflow with an ellipsis
    assert "x" * 60 not in out


def test_list_valued_prop_is_joined(books, capsys):
    put_entry(
        "multi", idx=5, title="Multi", extra={"type": "book", "author": ["Ursula", "K. Le Guin"]}
    )
    memo._list_memos_impl(entry_type="book", columns=["idx", "author"])
    out = capsys.readouterr().out
    assert "Ursula, K. Le Guin" in out


def test_props_column_without_type_filter(books, capsys):
    memo._list_memos_impl(columns=["idx", "author"])
    out = capsys.readouterr().out
    assert "Herbert" in out


# ── validation ────────────────────────────────────────────────────────────────


def test_validate_accepts_props_key():
    cols = ["idx", "author"]
    assert ConfigManager.validate("list.columns", cols) == cols


def test_cli_rejects_invalid_column_name(books, capsys):
    with pytest.raises(typer.Exit):
        memo.list_memos(
            ref=None,
            query=None,
            tag=None,
            exclude_tag=None,
            shortcuts_only=False,
            entry_type=None,
            lists_only=False,
            templates_only=False,
            per_page=None,
            page=1,
            sort_by=None,
            desc=None,
            rows=None,
            truncate=None,
            columns="idx,no!",
            display=None,
            json_output=False,
        )
    assert "Invalid --columns" in capsys.readouterr().err


def test_cli_rejects_missing_idx(books, capsys):
    with pytest.raises(typer.Exit):
        memo.list_memos(
            ref=None,
            query=None,
            tag=None,
            exclude_tag=None,
            shortcuts_only=False,
            entry_type=None,
            lists_only=False,
            templates_only=False,
            per_page=None,
            page=1,
            sort_by=None,
            desc=None,
            rows=None,
            truncate=None,
            columns="title",
            display=None,
            json_output=False,
        )
    assert "Invalid --columns" in capsys.readouterr().err


def test_config_still_rejects_non_list():
    with pytest.raises(ValidationError):
        ConfigManager.validate("list.columns", "idx,author")
