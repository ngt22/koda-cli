"""Templates: parsing, substitution, built-ins, `koda a --from`, list/edit/exec integration."""

import json
from datetime import datetime
from pathlib import Path

import pytest
import typer
from _helpers import put_entry

import koda.runtime as runtime
from koda import templates as t
from koda.commands import exec as exec_cmd
from koda.commands import memo
from koda.config import ConfigManager
from koda.md_store import parse_md


class FakeStdin:
    def __init__(self, tty=False):
        self._tty = tty

    def isatty(self):
        return self._tty

    def read(self):
        return ""


@pytest.fixture
def no_tty(monkeypatch):
    monkeypatch.setattr("sys.stdin", FakeStdin(tty=False))


def _add(name, *vars, **kw):
    memo.add(
        text=None,
        tag=kw.get("tag"),
        shortcut=kw.get("shortcut"),
        title=None,
        description=None,
        quiet=True,
        print_uid=False,
        print_idx=False,
        from_template=name,
        vars=list(vars),
        dry_run=kw.get("dry_run", False),
    )


# --- pure functions -------------------------------------------------------- #


def test_substitute_only_known_keys():
    assert t.substitute("a ${x} ${env} $1", {"x": "1"}) == "a 1 ${env} $1"


def test_substitute_drops_lines_whose_placeholders_are_all_empty():
    body = "Host ${h}\n    User ${u}\n    Port ${p}\nkeep ${unknown}"
    out = t.substitute(body, {"h": "pi", "u": "", "p": "22"}, drop_empty_lines=True)
    assert out == "Host pi\n    Port 22\nkeep ${unknown}"


def test_normalize_kinds():
    now = datetime(2026, 1, 2)
    assert t.normalize_value(t.Field("d", "d", kind="date"), "today", now) == "2026-01-02"
    checklist = t.Field("c", "c", kind="checklist")
    assert t.normalize_value(checklist, "milk\n\n- [x] eggs\n") == "- [ ] milk\n- [x] eggs"
    choice = t.Field("k", "k", kind="choice", choices=("a", "b"))
    assert t.normalize_value(choice, "b") == "b"
    with pytest.raises(t.TemplateError):
        t.normalize_value(choice, "z")


def test_parse_rejects_bad_fields():
    with pytest.raises(t.TemplateError):
        t.template_from_entry(
            parse_md("---\ntype: template\nfields: [{ask: x}]\n---\nb"), "x", True
        )
    with pytest.raises(t.TemplateError):
        t.template_from_entry(parse_md("---\ntitle: plain\n---\nb"), "x", True)


def test_render_output_metadata():
    tpl = t.load_builtin("song")
    values = {**t.builtin_values(), "title": "Foo", "artist": "Bar", "album": "", "lyrics": ""}
    values.update(released="", length="3:42")
    entry = t.render(tpl, values)
    assert entry.title == "Bar - Foo"
    assert entry.tags == "music"
    assert entry.extra == {"type": "song", "artist": "Bar", "length": "3:42"}
    assert entry.content == "# Bar - Foo"


_BOOK_VALUES = {
    "title": "Dune",
    "author": "",
    "published": "",
    "finished": "2026-01-01",
    "rating": "5",
    "notes": "",
}


def test_render_skips_empty_props_by_default():
    tpl = t.load_builtin("book")
    entry = t.render(tpl, {**t.builtin_values(), **_BOOK_VALUES})
    assert entry.extra == {"type": "book", "finished": "2026-01-01", "rating": "5"}


def test_render_keeps_empty_props_when_enabled():
    tpl = t.load_builtin("book")
    entry = t.render(tpl, {**t.builtin_values(), **_BOOK_VALUES}, empty_props=True)
    assert entry.extra == {
        "type": "book",
        "author": "",
        "published": "",
        "finished": "2026-01-01",
        "rating": "5",
    }


def test_builtins_are_ordered_and_all_parse():
    names = t.builtin_names()
    assert names == list(t.BUILTIN_ORDER)
    for name in names:
        tpl = t.load_builtin(name)
        assert tpl is not None and tpl.fields and tpl.title and tpl.description


@pytest.mark.parametrize("name", t.BUILTIN_ORDER)
def test_every_builtin_renders_with_required_fields(name):
    tpl = t.load_builtin(name)
    values = {f.key: (f.choices[0] if f.choices else "x") for f in tpl.fields if f.required}
    values = {**{f.key: "" for f in tpl.fields}, **values}
    entry = t.render(tpl, {**t.builtin_values(), **values})
    assert entry.content.strip()
    assert "${" not in (entry.title or "")


# --- koda a --from ---------------------------------------------------------- #


def test_add_from_builtin_saves_new_entry(db, no_tty):
    _add("ssh-host", "host=pi2", "hostname=192.168.1.20", tag=["home"])
    row = db.get_memo_by_shortcut("ssh-pi2")
    assert row.title == "ssh pi2"
    assert row.tags == "ssh,home"
    assert "HostName 192.168.1.20" in row.content
    assert "ProxyJump" not in row.content
    assert row.source == "local"


def test_add_from_missing_required_exits(db, no_tty, capsys):
    with pytest.raises(typer.Exit):
        _add("ssh-host", "host=pi2")
    assert "hostname" in capsys.readouterr().err
    assert db.get_memo_stats()[0] == 0


def test_add_from_unknown_field_exits(db, no_tty, capsys):
    with pytest.raises(typer.Exit):
        _add("ssh-host", "host=a", "hostname=b", "nope=c")
    assert "no field 'nope'" in capsys.readouterr().err


def test_add_from_unknown_template_exits(db, no_tty):
    with pytest.raises(typer.Exit) as exc:
        _add("does-not-exist")
    assert exc.value.exit_code == 2


def test_add_from_dry_run_saves_nothing(db, no_tty, capsys):
    _add("commit", "kind=feat", "subject=add templates", dry_run=True)
    out = capsys.readouterr().out
    assert "feat: add templates" in out
    assert db.get_memo_stats()[0] == 0


def test_add_from_empty_props_via_config(db, no_tty, tmp_path, monkeypatch):
    config_path = tmp_path / "empty-props.toml"
    config_path.write_text("[templates]\nempty_props = true\n")
    # Point the manager at an explicit config file (the vault fixture's
    # KODA_CONFIG_PATH points at a nonexistent one).
    monkeypatch.setattr(runtime, "_config", None)
    monkeypatch.setattr(runtime, "_config_sources", None)
    monkeypatch.setattr(runtime, "_config_manager", ConfigManager(config_path=config_path))
    _add("book", "title=Dune", "rating=5")
    props = db.get_latest_entry().props
    assert props["author"] == ""
    assert props["published"] == ""
    assert props["rating"] == "5"


def test_add_from_default_skips_empty_props(db, no_tty):
    _add("book", "title=Dune", "rating=5")
    props = db.get_latest_entry().props
    assert "author" not in props
    assert "published" not in props


def test_add_from_duplicate_shortcut_exits(db, no_tty):
    _add("ssh-host", "host=pi2", "hostname=a")
    with pytest.raises(typer.Exit):
        _add("ssh-host", "host=pi2", "hostname=b")


def test_add_from_interactive_prompts(db, monkeypatch):
    monkeypatch.setattr("sys.stdin", FakeStdin(tty=True))
    answers = iter(["nope", "chore", "", "", "Bump deps", ""])  # bad choice, empty subject
    asked = []

    def fake_input(prompt):
        asked.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(memo, "launch_editor", lambda path: None)
    _add("commit")
    assert db.get_latest_entry().content.startswith("chore: Bump deps")
    assert asked[0].startswith("Type (feat/fix/")
    assert len(asked) == 6


def test_vault_template_wins_over_builtin(db, no_tty):
    custom = "---\ntype: template\nfields: [{key: host, required: true}]\n---\nonly ${host}"
    entry = parse_md(custom)
    put_entry(entry.content, idx=5, shortcut="ssh-host", extra=entry.extra)
    _add("ssh-host", "host=box")
    assert db.get_latest_entry().content == "only box"


# --- list / edit / exec ----------------------------------------------------- #


def test_list_templates_json_includes_unshadowed_builtins(db, capsys):
    put_entry(
        "x ${a}", idx=0, shortcut="todo", extra={"type": "template", "fields": [{"key": "a"}]}
    )
    memo._emit_list_json(None, None, None, False, None, None, "template")
    data = json.loads(capsys.readouterr().out)
    names = [d["shortcut"] for d in data]
    assert names[0] == "todo" and data[0]["source"] == "local"
    assert names[1:] == [n for n in t.BUILTIN_ORDER if n != "todo"]
    assert all(d["source"] == "builtin" for d in data[1:])


def test_list_templates_table_shows_builtins(db, capsys):
    memo.list_memos(
        ref=None,
        query=None,
        tag=None,
        exclude_tag=None,
        shortcuts_only=False,
        entry_type=None,
        lists_only=False,
        templates_only=True,
        per_page=None,
        page=1,
        sort_by=None,
        desc=None,
        rows=None,
        truncate=None,
        columns=None,
        display=None,
        json_output=False,
    )
    out = capsys.readouterr().out
    assert "Built-in templates" in out and "ssh-host" in out


def test_edit_builtin_copies_into_vault(db, monkeypatch):
    monkeypatch.setattr(memo, "launch_editor", lambda path: None)
    memo.edit(ref="song", quiet=True)
    row = db.get_memo_by_shortcut("song")
    assert row is not None and row.props["type"] == "template"
    assert row.source == "local"


def test_exec_refuses_template(db, capsys):
    put_entry("echo ${a}", idx=0, shortcut="tpl", extra={"type": "template"})
    with pytest.raises(typer.Exit):
        exec_cmd.exec_memo(ref="tpl", extra=None, vars=None, force=False, dry_run=False)
    assert "is a template" in capsys.readouterr().err


def _feed(monkeypatch, answers):
    monkeypatch.setattr("sys.stdin", FakeStdin(tty=True))
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt: next(it))


def _put_checklist_template(db):
    """A vault checklist template (the migrated ``todo`` built-in used to be this)."""
    put_entry(
        "${items}",
        idx=0,
        shortcut="shopping",
        title="Shopping list",
        extra={
            "type": "template",
            "fields": [
                {"key": "name", "ask": "List name", "required": True},
                {
                    "key": "items",
                    "ask": "Items (one per line)",
                    "kind": "checklist",
                    "required": True,
                },
            ],
            "output": {"title": "${name}", "type": "list"},
        },
    )


def test_add_from_reads_checklist_inline(db, monkeypatch):
    _put_checklist_template(db)
    _feed(monkeypatch, ["groceries", "", "milk", "eggs", ""])  # empty items asks again
    monkeypatch.setattr(memo, "launch_editor", lambda path: pytest.fail("editor opened"))
    _add("shopping")
    assert db.get_latest_entry().content == "- [ ] milk\n- [ ] eggs"


def test_add_from_editor_command_opens_editor(db, monkeypatch):
    _put_checklist_template(db)
    _feed(monkeypatch, ["groceries", ":e"])

    def fake_editor(path):
        Path(path).write_text("milk\n")

    monkeypatch.setattr(memo, "launch_editor", fake_editor)
    _add("shopping")
    assert db.get_latest_entry().content == "- [ ] milk"


def test_add_from_aborts_when_required_editor_field_left_empty(db, monkeypatch, capsys):
    _put_checklist_template(db)
    _feed(monkeypatch, ["groceries", ":e"])
    opened = []
    monkeypatch.setattr(memo, "launch_editor", lambda path: opened.append(path))
    with pytest.raises(typer.Exit):
        _add("shopping")
    assert len(opened) == 1
    assert "items is required" in capsys.readouterr().err
    row = db.get_latest_entry()
    assert row is not None and row.props["type"] == "template"  # only the seeded template


def test_add_from_todo_template_saves_one_todo_entry(db, monkeypatch):
    _feed(monkeypatch, ["buy milk", "today"])
    monkeypatch.setattr(memo, "launch_editor", lambda path: pytest.fail("editor opened"))
    _add("todo")
    row = db.get_latest_entry()
    assert row.title == "buy milk"
    assert row.content == "buy milk"
    assert row.props["type"] == "todo"
    assert "todo" in (row.tags or "").split(",")
    assert row.props["due"]  # "today" resolved to an actual date


def test_add_from_todo_template_merges_extra_tags(db, monkeypatch):
    _feed(monkeypatch, ["buy milk", ""])
    _add("todo", tag=["buy"])
    row = db.get_latest_entry()
    assert row.tags.split(",") == ["todo", "buy"]


def test_add_from_ctrl_c_on_prompt_aborts(db, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", FakeStdin(tty=True))

    def interrupt(prompt):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    with pytest.raises(typer.Exit):
        _add("commit")
    assert "Aborted" in capsys.readouterr().err
