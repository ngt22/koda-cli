#!/usr/bin/env python3
"""Build a deterministic asciinema cast for the README demo.

Each real `koda` command is executed under a PTY (so Rich keeps its colors),
its output captured, and an asciinema v2 cast is assembled with synthetic but
natural-looking typing/pause timing. This makes the demo fully reproducible in
any environment, including headless CI where live recording loses keystroke
timing.

Run via assets/record-demo.sh (it then renders the GIF with agg).
"""

from __future__ import annotations

import json
import os
import pty
import select
import shutil
import sys
import tempfile
from pathlib import Path

COLS, ROWS = 92, 22
PROMPT = "\x1b[1;36m$\x1b[0m "
TYPE_DELAY = 0.05  # per character
PRE_RUN_PAUSE = 0.35  # after typing, before Enter
POST_RUN_PAUSE = 1.6  # after output, before next command
END_PAUSE = 1.8

# The demo story: save a long git command and a templated one, list them, then
# run each by shortcut so the viewer sees koda as a launcher. Commands run in a
# throwaway git repo (see make_repo) so `koda x glog` prints a real graph.
COMMANDS = [
    "koda add 'git log --oneline --graph --decorate -8' -s glog -t git",
    "koda add 'echo \"Deploying to ${env}...\"' -s deploy -t ops",
    "koda list",
    "koda x glog",
    "koda x deploy -V env=prod",
]

# Small fixed history with a merged branch, so the graph is worth looking at.
REPO_SCRIPT = """
git init -q -b main
c() { git commit -q --allow-empty -m "$1"; }
c 'init project'
c 'add config loader'
git checkout -q -b feature/search
c 'add fuzzy search'
c 'search: rank by recency'
git checkout -q main
c 'fix typo in README'
git merge -q --no-ff -m 'merge feature/search' feature/search
c 'release v1.2.0'
git tag v1.2.0
"""


def make_repo(path: Path, env: dict[str, str]) -> None:
    import subprocess

    subprocess.run(["bash", "-c", REPO_SCRIPT], cwd=path, env=env, check=True)


def run_pty(cmd: str, env: dict[str, str]) -> str:
    """Run `cmd` under a PTY and return its combined output as text."""
    chunks: list[bytes] = []
    pid, fd = pty.fork()
    if pid == 0:  # child
        os.environ.update(env)
        os.environ["COLUMNS"] = str(COLS)
        os.environ["LINES"] = str(ROWS)
        os.chdir(env["KODA_DEMO_REPO"])
        os.execvp("bash", ["bash", "-c", cmd])
    while True:
        try:
            r, _, _ = select.select([fd], [], [], 5)
        except OSError:
            break
        if not r:
            break
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
    os.waitpid(pid, 0)
    os.close(fd)
    return b"".join(chunks).decode("utf-8", "replace")


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/demo.cast")

    # Throwaway vault and config, so the demo never touches the real ~/.koda-cli.
    env = dict(os.environ)
    vault = Path(tempfile.mkdtemp(prefix="koda-demo-"))
    env["KODA_VAULT_PATH"] = str(vault)
    env["KODA_VAULT_PATH_OVERRIDE"] = "1"  # the temp dir is outside $HOME
    env["KODA_CONFIG_PATH"] = str(vault / "config.toml")
    repo = Path(tempfile.mkdtemp(prefix="koda-demo-repo-"))
    env["KODA_DEMO_REPO"] = str(repo)
    env.update(
        GIT_PAGER="cat",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_AUTHOR_NAME="demo",
        GIT_AUTHOR_EMAIL="demo@example.com",
        GIT_COMMITTER_NAME="demo",
        GIT_COMMITTER_EMAIL="demo@example.com",
        GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
    )
    make_repo(repo, env)

    events: list[list] = []
    t = 0.0

    def emit(data: str) -> None:
        events.append([round(t, 3), "o", data])

    for cmd in COMMANDS:
        emit(PROMPT)
        for ch in cmd:
            t += TYPE_DELAY
            emit(ch)
        t += PRE_RUN_PAUSE
        emit("\r\n")
        # Normalize bare LF to CRLF so the terminal renderer aligns columns.
        output = run_pty(cmd, env).replace("\r\n", "\n").replace("\n", "\r\n")
        emit(output)
        t += POST_RUN_PAUSE
    emit(PROMPT)
    t += END_PAUSE
    emit("")
    shutil.rmtree(vault, ignore_errors=True)
    shutil.rmtree(repo, ignore_errors=True)

    header = {"version": 2, "width": COLS, "height": ROWS, "title": "koda-cli"}
    with out_path.open("w") as f:
        f.write(json.dumps(header) + "\n")
        for ev in events:
            f.write(json.dumps(ev) + "\n")
    print(f"Wrote {out_path} ({len(events)} events, {events[-1][0]:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
