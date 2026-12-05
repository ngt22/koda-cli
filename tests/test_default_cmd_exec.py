"""defaults.cmd = exec: `koda <ref>` runs like `koda x <ref>`; bare `koda` never executes."""

import pytest
from typer.testing import CliRunner

import koda.runtime as runtime
from koda.commands import exec as exec_mod
from koda.config import ConfigManager
from koda.main import app

runner = CliRunner()


@pytest.fixture
def execvp(monkeypatch):
    calls = []
    monkeypatch.setenv("KODA_DEFAULT_CMD", "exec")
    monkeypatch.setattr(runtime, "_config", None)
    monkeypatch.setattr(exec_mod.os, "execvp", lambda _f, argv: calls.append(argv))
    return calls


def test_exec_is_a_valid_default():
    assert ConfigManager.validate("defaults.cmd", "exec") == "exec"


def test_bare_ref_executes(seed, execvp):
    seed("docker compose up -d", shortcut="dcu")
    result = runner.invoke(app, ["dcu", "llama-server"])
    assert result.exit_code == 0, result.output
    assert execvp == [["sh", "-c", 'docker compose up -d "$@"', "sh", "llama-server"]]


def test_double_dash_passes_option_like_args(seed, execvp):
    seed("docker compose up -d", shortcut="dcu")
    result = runner.invoke(app, ["dcu", "--", "--build"])
    assert result.exit_code == 0, result.output
    assert execvp == [["sh", "-c", 'docker compose up -d "$@"', "sh", "--build"]]


def test_exec_options_apply(seed, execvp):
    seed("echo hi", shortcut="hi")
    result = runner.invoke(app, ["hi", "-n"])
    assert result.exit_code == 0, result.output
    assert result.output == "sh -c 'echo hi'\n"
    assert execvp == []


def test_unknown_ref_does_not_execute(seed, execvp):
    seed("echo hi", shortcut="hi")
    result = runner.invoke(app, ["lsit"])
    assert result.exit_code != 0
    assert execvp == []


def test_bare_koda_prints_instead_of_executing(seed, execvp):
    seed("echo LATEST")
    result = runner.invoke(app, [])
    assert result.exit_code == 0, result.output
    assert result.output == "echo LATEST"
    assert execvp == []


def test_subcommands_and_aliases_unaffected(seed, execvp):
    seed("echo hi", shortcut="hi")
    result = runner.invoke(app, ["r", "hi"])
    assert result.exit_code == 0, result.output
    assert result.output == "echo hi"
    assert execvp == []


def test_remote_entry_still_gated(write_md, execvp):
    write_md("echo SHOULD_NOT_RUN", idx=1, shortcut="rem", source="remote")
    result = runner.invoke(app, ["rem"])
    assert result.exit_code != 0
    assert execvp == []


def test_pick_without_flags_executes(seed, execvp, monkeypatch):
    row = seed("echo PICKED")
    monkeypatch.setattr(exec_mod, "pick_with_fzf", lambda _c: str(row.idx))
    result = runner.invoke(app, ["pick"])
    assert result.exit_code == 0, result.output
    assert execvp == [["sh", "-c", "echo PICKED"]]
