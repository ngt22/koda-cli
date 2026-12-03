"""Shared idx is fixed automatically: the oldest entry keeps it, the rest move past the maximum."""

import subprocess

import pytest

import koda.runtime as runtime
from koda.commands import git, memo
from koda.reconcile import compute_sync_diff, reconcile_all, snapshot_idx


def test_snapshot_idx_returns_uid_to_idx_map(db, seed):
    a = seed("alpha")
    b = seed("beta")
    assert snapshot_idx(db) == {a.uid: a.idx, b.uid: b.idx}


def test_compute_sync_diff_classifies_added_removed_moved():
    diff = compute_sync_diff(
        {"a": 0, "b": 1, "c": 2},
        {"a": 0, "c": 5, "d": 6},
    )
    assert diff["added"] == ["d"]
    assert diff["removed"] == ["b"]
    assert diff["moved"] == [("c", 2, 5)]


def test_oldest_entry_keeps_shared_idx(vault, db, write_md):
    write_md("newer", idx=3, uid="newer-uid-000001", created_at="2026-02-01 00:00:00")
    write_md("older", idx=3, uid="older-uid-000001", created_at="2026-01-01 00:00:00")
    write_md("top", idx=7, uid="top-uid-00000001")

    moves = reconcile_all(db, vault / "entries", force=True)

    assert db.get_memo_by_uid("older-uid-000001").idx == 3
    assert db.get_memo_by_uid("newer-uid-000001").idx == 8
    assert [(row.uid, old, new) for row, old, new in moves] == [("newer-uid-000001", 3, 8)]
    assert "idx: 8" in (vault / "entries" / db.path_for("newer-uid-000001")).read_text()


def test_same_created_at_breaks_tie_by_uid(vault, db, write_md):
    write_md("b", idx=0, uid="bbbb-uid-0000001")
    write_md("a", idx=0, uid="aaaa-uid-0000001")

    reconcile_all(db, vault / "entries", force=True)

    assert db.get_memo_by_uid("aaaa-uid-0000001").idx == 0
    assert db.get_memo_by_uid("bbbb-uid-0000001").idx == 1


def test_moved_entry_keeps_trust_state(vault, db, write_md):
    write_md("local", idx=2, uid="local-uid-000001", created_at="2026-01-01 00:00:00")
    write_md(
        "remote",
        idx=2,
        uid="remote-uid-00001",
        created_at="2026-01-02 00:00:00",
        source="remote",
    )

    reconcile_all(db, vault / "entries", force=True)

    moved = db.get_memo_by_uid("remote-uid-00001")
    assert moved.idx == 3
    assert moved.source == "remote"
    assert db.get_memo_by_uid("local-uid-000001").source == "local"


def test_no_moves_when_unique(vault, db, seed):
    seed("alpha")
    seed("beta")
    assert reconcile_all(db, vault / "entries", force=True) == []


# ── end-to-end two-machine convergence ───────────────────────────────────────


def _switch_vault(monkeypatch, vault_dir, config_path):
    monkeypatch.setenv("KODA_VAULT_PATH", str(vault_dir))
    monkeypatch.setenv("KODA_VAULT_PATH_OVERRIDE", "1")
    monkeypatch.setenv("KODA_CONFIG_PATH", str(config_path))
    monkeypatch.setattr(runtime, "_config", None)
    monkeypatch.setattr(runtime, "_config_sources", None)
    monkeypatch.setattr(runtime, "_config_manager", None)
    monkeypatch.setattr(runtime, "_db", None)


@pytest.fixture
def bare_remote(tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    return remote


def _configure_git(vault, remote, email, name):
    subprocess.run(["git", "init", "-q", str(vault)], check=True)
    subprocess.run(["git", "-C", str(vault), "remote", "add", "origin", str(remote)], check=True)
    subprocess.run(["git", "-C", str(vault), "config", "user.email", email], check=True)
    subprocess.run(["git", "-C", str(vault), "config", "user.name", name], check=True)


def _checkout_from_remote(vault, remote, ref_machine):
    subprocess.run(["git", "-C", str(vault), "fetch", "-q", "origin"], check=True)
    branch = subprocess.run(
        ["git", "-C", str(ref_machine), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(
        ["git", "-C", str(vault), "checkout", "-q", "-B", branch, f"origin/{branch}"],
        check=True,
    )


def _git_out(vault, *args):
    return subprocess.run(
        ["git", "-C", str(vault), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def test_concurrent_adds_converge_without_manual_resolve(tmp_path, bare_remote, monkeypatch):
    machine_a = tmp_path / "machine-a"
    machine_a.mkdir()
    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    memo._write_new_entry("entry one", "", None, None, None)
    memo._write_new_entry("entry two", "", None, None, None)
    _configure_git(machine_a, bare_remote, "a@example.com", "A")
    git.push(dry_run=False)

    machine_b = tmp_path / "machine-b"
    machine_b.mkdir()
    _configure_git(machine_b, bare_remote, "b@example.com", "B")
    _checkout_from_remote(machine_b, bare_remote, machine_a)

    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    x = memo._write_new_entry("X from A", "", None, None, None)
    git.push(dry_run=False)

    _switch_vault(monkeypatch, machine_b, tmp_path / "b.toml")
    runtime.init_db()
    y = memo._write_new_entry("Y from B", "", None, None, None)
    assert x.idx == y.idx == 2

    git.push(dry_run=False)

    db_b = runtime.get_db()
    keeper, mover = sorted([x, y], key=lambda e: (e.created_at, e.uid))
    assert db_b.get_memo_by_uid(keeper.uid).idx == 2
    assert db_b.get_memo_by_uid(mover.uid).idx == 3
    assert _git_out(machine_b, "status", "--porcelain") == ""

    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    git.pull(dry_run=False)
    db_a = runtime.get_db()
    assert db_a.get_memo_by_uid(keeper.uid).idx == 2
    assert db_a.get_memo_by_uid(mover.uid).idx == 3
    assert _git_out(machine_a, "status", "--porcelain") == ""
    assert _git_out(machine_a, "rev-parse", "HEAD") == _git_out(machine_b, "rev-parse", "HEAD")


def test_pull_commits_idx_moves_locally(tmp_path, bare_remote, monkeypatch):
    machine_a = tmp_path / "machine-a"
    machine_a.mkdir()
    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    memo._write_new_entry("base", "", None, None, None)
    _configure_git(machine_a, bare_remote, "a@example.com", "A")
    git.push(dry_run=False)

    machine_b = tmp_path / "machine-b"
    machine_b.mkdir()
    _configure_git(machine_b, bare_remote, "b@example.com", "B")
    _checkout_from_remote(machine_b, bare_remote, machine_a)

    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    memo._write_new_entry("X from A", "", None, None, None)
    git.push(dry_run=False)

    _switch_vault(monkeypatch, machine_b, tmp_path / "b.toml")
    runtime.init_db()
    memo._write_new_entry("Y from B", "", None, None, None)
    subprocess.run(["git", "-C", str(machine_b), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(machine_b), "commit", "-q", "-m", "local"], check=True)

    git.pull(dry_run=False)

    idxs = sorted(row.idx for row in runtime.get_db().get_memos())
    assert idxs == [0, 1, 2]
    assert _git_out(machine_b, "status", "--porcelain") == ""


def test_deletion_syncs_to_other_machine(tmp_path, bare_remote, monkeypatch):
    machine_a = tmp_path / "machine-a"
    machine_a.mkdir()
    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    keep = memo._write_new_entry("keep", "", None, None, None)
    gone = memo._write_new_entry("gone", "", None, None, None)
    _configure_git(machine_a, bare_remote, "a@example.com", "A")
    git.push(dry_run=False)

    machine_b = tmp_path / "machine-b"
    machine_b.mkdir()
    _configure_git(machine_b, bare_remote, "b@example.com", "B")
    _checkout_from_remote(machine_b, bare_remote, machine_a)
    _switch_vault(monkeypatch, machine_b, tmp_path / "b.toml")
    runtime.init_db()
    assert runtime.get_db().get_memo_by_uid(gone.uid) is not None

    _switch_vault(monkeypatch, machine_a, tmp_path / "a.toml")
    runtime.init_db()
    memo.rm([str(gone.idx)], tag=None, query=None, all_entries=False, force=True)
    git.push(dry_run=False)

    _switch_vault(monkeypatch, machine_b, tmp_path / "b.toml")
    runtime.init_db()
    git.pull(dry_run=False)
    assert runtime.get_db().get_memo_by_uid(gone.uid) is None
    assert runtime.get_db().get_memo_by_uid(keep.uid) is not None
