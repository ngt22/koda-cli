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


# ── the ``*`` (all-props) sentinel ─────────────────────────────────────────────


def test_all_props_token_expands_to_type_props(books, capsys):
    # With --type book the `type` column is redundant (the filter key), so the
    # expansion shows only the other props actually present on the books.
    memo._list_memos_impl(entry_type="book", columns=["idx", "title", "*"])
    out = capsys.readouterr().out
    assert "author" in out and "rating" in out  # expanded props columns
    assert "Herbert" in out and "5" in out
    assert "type" not in out.splitlines()[0]  # the filter key is dropped


def test_all_props_token_includes_type_without_filter(books, capsys):
    # Without a type filter, `type` is useful information and is kept.
    memo._list_memos_impl(columns=["idx", "type", "*"])
    out = capsys.readouterr().out
    assert "book" in out  # the `type` column renders its value


def test_all_props_token_expands_in_place(books, capsys):
    # The token is replaced where it appears, not appended at the end.
    memo._list_memos_impl(entry_type="book", columns=["idx", "*", "title"])
    out = capsys.readouterr().out
    header = out.splitlines()[0]
    assert header.index("author") < header.index("Title")


def test_all_props_token_does_not_duplicate_explicit_columns(books, capsys):
    # `author` is listed explicitly and also appears via `*`; it must show once.
    memo._list_memos_impl(entry_type="book", columns=["idx", "author", "*"])
    out = capsys.readouterr().out
    header = out.splitlines()[0]
    assert header.count("author") == 1


def test_all_props_token_scans_entries_beyond_first_page(db, capsys):
    # The expansion scans every matching entry, so a prop that only exists on a
    # later page still becomes a column.
    put_entry("first", idx=0, title="First", extra={"type": "book", "author": "A"})
    put_entry("second", idx=1, title="Second", extra={"type": "book", "author": "B", "isbn": "123"})
    memo._list_memos_impl(entry_type="book", columns=["idx", "*"], per_page=1, page=2)
    out = capsys.readouterr().out
    assert "isbn" in out  # picked up from the entry not on page 1


def test_get_prop_keys_returns_distinct_sorted_keys(db):
    put_entry("a", idx=0, title="A", extra={"type": "book", "author": "X", "rating": 5})
    put_entry("b", idx=1, title="B", extra={"type": "book", "director": "D"})
    keys = db.get_prop_keys(entry_type="book")
    assert keys == ["author", "director", "rating", "type"]


def test_validate_accepts_all_props_token():
    cols = ["idx", "title", "*"]
    assert ConfigManager.validate("list.columns", cols) == cols


def test_all_props_token_still_requires_idx():
    with pytest.raises(ValidationError):
        ConfigManager.validate("list.columns", ["title", "*"])
