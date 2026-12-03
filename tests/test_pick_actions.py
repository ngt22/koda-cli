"""`koda pick` action flags run the picked entry through the real command functions.

fzf is mocked (``pick_with_fzf`` returns the chosen ref) and ``os.execvp`` is
captured, so `pick -x` is exercised end to end through the CLI parser.
"""

import pytest
from typer.testing import CliRunner

from koda.commands import exec as exec_mod
from koda.commands import memo
from koda.main import app

runner = CliRunner()


@pytest.fixture
def picked(monkeypatch):
    """Make fzf "select" ``ref`` and capture the argv handed to ``os.execvp``."""
    state = {"argv": None}

    def choose(ref):
        monkeypatch.setattr(exec_mod, "pick_with_fzf", lambda _candidates: ref)

    def fake_execvp(_file, argv):
        state["argv"] = argv

    monkeypatch.setattr(exec_mod.os, "execvp", fake_execvp)
    state["choose"] = choose
    return state


def test_pick_exec_runs_selected_entry(seed, picked):
    row = seed("echo PICKED", shortcut="hi")
    picked["choose"](str(row.idx))

    result = runner.invoke(app, ["pick", "-x"])

    assert result.exit_code == 0, result.output
    assert picked["argv"] == ["sh", "-c", "echo PICKED"]


def test_pick_exec_still_gates_remote_entry(write_md, picked):
    row = write_md("echo SHOULD_NOT_RUN", idx=1, source="remote")
    picked["choose"](str(row.idx))

    result = runner.invoke(app, ["pick", "-x"])

    assert result.exit_code != 0
    assert picked["argv"] is None
    assert "koda edit" in result.output


def test_pick_edit_reports_update(seed, picked, monkeypatch):
    row = seed("echo EDIT_ME")
    picked["choose"](str(row.idx))
    monkeypatch.setattr(memo, "launch_editor", lambda _path: None)

    result = runner.invoke(app, ["pick", "-e"])

    assert result.exit_code == 0, result.output
    assert f"Entry [{row.idx}] updated." in result.output
