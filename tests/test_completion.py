"""Shell completion: shortcuts, tags, types, templates; and the end-to-end zsh output."""

import pytest
from _helpers import put_entry
from typer.testing import CliRunner

from koda import completion
from koda.main import app


@pytest.fixture
def seeded(db):
    put_entry("echo hi", idx=0, shortcut="hello", tags="dev")
    put_entry("ls -la", idx=1, shortcut="ll", tags="dev,fs", title="List files")
    put_entry("- [ ] milk", idx=2, shortcut="groceries", tags="home", extra={"type": "list"})
    put_entry("Host ${host}", idx=3, shortcut="ssh-host", extra={"type": "template"})
    put_entry("no shortcut", idx=4, tags="misc")
    return db


def test_ref_uses_title_then_first_line(seeded):
    assert completion.complete_ref("") == [
        ("groceries", "- [ ] milk"),
        ("hello", "echo hi"),
        ("ll", "List files"),
        ("ssh-host", "Host ${host}"),
    ]
    assert completion.complete_ref("h") == [("hello", "echo hi")]


def test_shortcuts_by_type(seeded):
    assert [n for n, _ in completion.shortcut_candidates("list")] == ["groceries"]


def test_tags_complete_last_comma_item(seeded):
    assert completion.complete_tag("") == ["dev", "fs", "home", "misc"]
    assert completion.complete_tag("m") == ["misc"]
    assert completion.complete_tag("dev,") == ["dev,fs", "dev,home", "dev,misc"]


def test_types(seeded):
    assert completion.complete_type("") == ["list", "template"]


def test_template_merges_bundled_without_overriding_vault(seeded):
    bundled = [("ssh-host", "bundled"), ("daily", "Daily note")]
    assert completion.complete_template("", extra=lambda: bundled) == [
        ("daily", "Daily note"),
        ("ssh-host", "Host ${host}"),
    ]


def test_sees_files_added_outside_koda(seeded, vault):
    (vault / "entries" / "new.md").write_text("---\nshortcut: fresh\n---\nbody\n")
    assert "fresh" in [n for n, _ in completion.complete_ref("")]


def test_missing_vault_yields_nothing(vault, monkeypatch, tmp_path):
    monkeypatch.setenv("KODA_VAULT_PATH", str(tmp_path / "absent"))
    assert completion.complete_ref("") == []
    assert not (tmp_path / "absent").exists()


def _zsh(args):
    env = {"_KODA_COMPLETE": "complete_zsh", "_TYPER_COMPLETE_ARGS": args}
    return CliRunner().invoke(app, [], prog_name="koda", env=env).output


@pytest.mark.parametrize(
    "args, expected",
    [
        ("koda s h", '"hello":"echo hi"'),
        ("koda x l", '"ll":"List files"'),
        ("koda l -t f", '"fs"'),
        ("koda l --type t", '"template"'),
        ("koda t 1 -T m", '"misc"'),
        ("koda gro", '"groceries":"- [ ] milk"'),
    ],
)
def test_zsh_end_to_end(seeded, args, expected):
    assert expected in _zsh(args)


def test_top_level_still_lists_commands(seeded):
    out = _zsh("koda ")
    assert '"show":' in out and '"hello":"echo hi"' in out
