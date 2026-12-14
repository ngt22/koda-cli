"""Shell completion: shortcuts, tags, types, templates, config; and the end-to-end zsh output."""

import pytest
from _helpers import put_entry

try:
    from typer._click import Command, Context  # typer >= 0.26 vendors click
except ImportError:
    from click import Command, Context

from typer.testing import CliRunner

from koda import completion
from koda.config import ALL_KEYS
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


def test_template_lists_vault_then_unshadowed_builtins(seeded):
    from koda.templates import builtin_names

    names = [n for n, _ in completion.complete_template("")]
    assert names[0] == "ssh-host"
    assert names.count("ssh-host") == 1
    assert set(builtin_names()) <= set(names)
    assert completion.complete_template("tod") == [("todo", "Todo list")]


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
        ("koda a --from to", '"todo":"Todo list"'),
    ],
)
def test_zsh_end_to_end(seeded, args, expected):
    assert expected in _zsh(args)


def test_top_level_still_lists_commands(seeded):
    out = _zsh("koda ")
    assert '"show":' in out and '"hello":"echo hi"' in out


def _value_ctx(**params):
    ctx = Context(Command("set"))
    ctx.params = params
    return ctx


def test_complete_config_key_lists_all_keys():
    assert completion.complete_config_key("") == list(ALL_KEYS)
    assert completion.complete_config_key("list.") == [k for k in ALL_KEYS if k.startswith("list.")]
    assert completion.complete_config_key("zz") == []


def test_complete_config_value_uses_typed_key():
    ctx = _value_ctx(key="defaults.cmd")
    assert completion.complete_config_value(ctx, "") == ["raw", "list", "show", "add", "exec"]
    assert completion.complete_config_value(ctx, "r") == ["raw"]
    assert completion.complete_config_value(_value_ctx(key="list.per_page"), "") == []
    assert completion.complete_config_value(_value_ctx(key="nope"), "") == []
    assert completion.complete_config_value(_value_ctx(), "") == []


@pytest.mark.parametrize(
    "args, expected, excluded",
    [
        ("koda config set ", '"defaults.cmd"', '"raw"'),
        ("koda config set defaults.cmd ", '"raw"', '"defaults.cmd"'),
        ("koda config get list.", '"list.per_page"', '"defaults.cmd"'),
    ],
)
def test_zsh_config_completion(seeded, args, expected, excluded):
    out = _zsh(args)
    assert expected in out
    assert excluded not in out


def test_zsh_list_survives_awkward_descriptions(db):
    put_entry("curl -s -X POST http://127.0.0.1:8188/prompt \\\n  -d @x", idx=0, shortcut="ac")
    put_entry(
        "docs/18_実装ロードマップ_業界標準化.md の §0 実行プロトコルに従い次へ",
        idx=1,
        shortcut="bm",
    )
    put_entry(
        "scp \"$(find . -name '*.webm' | head -1)\" gram:Downloads/`date`", idx=2, shortcut="cp"
    )
    put_entry("- [ ] [bold]milk[/bold]", idx=3, shortcut="todo")
    lines = _zsh("koda s ").splitlines()
    assert lines[0].startswith("_arguments '*: :((") and lines[-1].endswith("))'")
    assert len(lines) == 4
    assert all('\\"' not in ln for ln in lines)
    assert '"todo":"- [ ] [bold]milk[/bold]"' in lines[-1]
