"""Config: defaults < TOML file < env, with validation."""

import json
import os
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10 has no stdlib tomllib; fall back to the tomli backport.
    import tomli as tomllib

from .cli_utils import stderr_console
from .models import VALID_SORT_COLUMNS


def xdg_data_home() -> Path:
    """$XDG_DATA_HOME if absolute, else ~/.local/share (per the XDG spec)."""
    env = os.getenv("XDG_DATA_HOME", "")
    return Path(env) if env and Path(env).is_absolute() else Path.home() / ".local" / "share"


def default_vault_dir() -> Path:
    return xdg_data_home() / "koda"


DEFAULT_VAULT_DIR = default_vault_dir()

DEFAULT_CONFIG_DIR = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "koda"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.toml"


def resolve_config_path() -> Path:
    """``$KODA_CONFIG_PATH`` or the XDG default, resolved at call time.

    Reading the env var here (not at import time) means a ``KODA_CONFIG_PATH``
    set after ``koda.config`` is imported is honored — e.g. by the test
    fixtures — instead of leaking the user's real config into them.
    """
    return Path(os.getenv("KODA_CONFIG_PATH", DEFAULT_CONFIG_PATH))


VALID_LIST_COLUMNS = ["idx", "uid", "sc", "tags", "title", "content", "created_at"]
REQUIRED_LIST_COLUMNS = {"idx"}

# Sentinel that expands, in place, to every frontmatter (props) key present on
# the matched entries (``list.columns = ["idx", "title", "*"]``). ``*`` cannot be
# a props key name (PROPS_KEY_RE requires a leading letter/digit/underscore), so
# it never collides. Unknown keys are picked up automatically.
ALL_PROPS_TOKEN = "*"

COLUMN_DEFS: dict = {
    "idx": ("IDX", {"justify": "right", "width": 4}),
    "uid": ("UID", {"width": 16, "style": "dim"}),
    "sc": ("SC", {"width": 10, "style": "bold green"}),
    "tags": ("Tags", {"style": "magenta", "width": 15}),
    "title": ("Title", {"style": "bold", "ratio": 1}),
    "content": ("Content", {"ratio": 1}),
    "created_at": ("Created At", {"width": 19}),
}

# Frontmatter keys koda does not manage may also be listed as columns (e.g.
# ``--columns idx,title,author``); anything not a built-in resolves to a props key.
PROPS_KEY_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_ -]*")
# ``max_width`` (not ``width``) so the column can shrink when the ``*`` sentinel
# expands to many props and the table would otherwise overflow the terminal.
PROPS_COLUMN_KWARGS: dict = {"max_width": 20, "overflow": "ellipsis"}


EXEC_SHELL_ALLOWLIST = ("sh", "bash", "zsh", "fish")

EXAMPLE_TEMPLATE = (
    "# Koda configuration\n"
    "# Uncomment and edit values to override defaults.\n\n"
    "# [defaults]\n"
    '# cmd = "raw"      # raw | list | show | add\n\n'
    "# [list]\n"
    "# per_page = 20\n"
    "# rows = 1         # 0 = all lines\n"
    "# truncate = 80    # 0 = no truncation\n"
    '# sort_by = "idx"\n'
    "# desc = false\n"
    '# display = "title"   # title | body | full | both\n\n'
    "# [vault]\n"
    f'# path = "{DEFAULT_VAULT_DIR}"   # directory holding entries/*.md; open this in Obsidian\n\n'
    "# [templates]\n"
    "# Keep props listed in a template's `output.props` even when the answer is empty\n"
    "# (an empty-value prop you can fill in later, instead of no prop at all).\n"
    "# empty_props = false\n\n"
    "# [exec]\n"
    '# shell = "sh"\n'
    "# Prompt before running entries pulled from a remote (source=remote).\n"
    "# Setting this false DISABLES that safety check — a compromised sync\n"
    "# remote could then run code via `koda x` with no confirmation. Leave\n"
    "# true unless you fully trust your sync remote.\n"
    "# confirm_remote = true\n"
)


# KODA_DB_PATH_OVERRIDE is the pre-0.6 name, still honored.
PATH_OVERRIDE_ENVS = ("KODA_VAULT_PATH_OVERRIDE", "KODA_DB_PATH_OVERRIDE")

# vault.path must not point into these: koda writes files and runs git init there.
_HOME_DENYLIST = (
    ".ssh",
    ".gnupg",
    ".aws",
    ".config",
    ".kube",
    ".docker",
    ".gcloud",
    ".azure",
)


def vault_path_allowed(v: Any) -> bool:
    """Default vault, or under $HOME outside sensitive dot-dirs; the override env skips checks."""
    if any(os.getenv(name) for name in PATH_OVERRIDE_ENVS):
        return True
    if not isinstance(v, str) or not v.strip():
        return False
    try:
        resolved = Path(v).expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    if resolved == DEFAULT_VAULT_DIR.resolve():
        return True
    home = Path.home().resolve()
    try:
        rel = resolved.relative_to(home)
    except ValueError:
        return False
    return rel.parts[:1] not in [(d,) for d in _HOME_DENYLIST]


def valid_exec_shell(v: Any) -> bool:
    """Allowlisted shell name that resolves to an absolute executable (blocks exec.shell hijack)."""
    if not isinstance(v, str) or not v.strip():
        return False
    if Path(v).name not in EXEC_SHELL_ALLOWLIST:
        return False
    resolved = shutil.which(v)
    return resolved is not None and Path(resolved).is_absolute()


_TOML_STR_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}


def toml_basic_string(value: str) -> str:
    """Escaped TOML basic string; prevents key injection via ``"`` or newlines."""
    out = []
    for ch in value:
        if ch in _TOML_STR_ESCAPES:
            out.append(_TOML_STR_ESCAPES[ch])
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{ord(ch):04X}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


DEFAULT_CMDS = ("raw", "list", "show", "add", "exec")
DISPLAY_MODES = ("title", "body", "full", "both")


@dataclass
class Config:
    defaults_cmd: str = "raw"
    list_per_page: int = 20
    list_rows: int = 1
    list_truncate: int = 80
    list_sort_by: str = "idx"
    list_desc: bool = False
    list_columns: list[str] = field(default_factory=lambda: ["idx", "sc", "tags", "content"])
    list_display: str = "title"
    vault_path: str = str(DEFAULT_VAULT_DIR)
    templates_empty_props: bool = False
    exec_shell: str = "sh"
    exec_confirm_remote: bool = True


def _attr(dotkey: str) -> str:
    return dotkey.replace(".", "_", 1)


@dataclass(frozen=True)
class FieldSpec:
    type: type
    validator: Callable[[Any], bool] | None = None
    error: str = ""
    choices: tuple[str, ...] | None = None


_FIELD_SPECS: dict[str, FieldSpec] = {
    "defaults.cmd": FieldSpec(
        str,
        lambda v: v in DEFAULT_CMDS,
        "must be 'raw', 'list', 'show', 'add', or 'exec'",
        choices=DEFAULT_CMDS,
    ),
    "list.per_page": FieldSpec(int, lambda v: v >= 1, "must be >= 1"),
    "list.rows": FieldSpec(int, lambda v: v >= 0, "must be >= 0"),
    "list.truncate": FieldSpec(int, lambda v: v >= 0, "must be >= 0"),
    "list.sort_by": FieldSpec(
        str,
        lambda v: v in VALID_SORT_COLUMNS,
        f"must be one of: {', '.join(sorted(VALID_SORT_COLUMNS))}",
        choices=tuple(sorted(VALID_SORT_COLUMNS)),
    ),
    "list.desc": FieldSpec(bool, choices=("true", "false")),
    "list.columns": FieldSpec(
        list,
        lambda v: (
            isinstance(v, list)
            and len(v) > 0
            and all(
                c == ALL_PROPS_TOKEN or c in VALID_LIST_COLUMNS or PROPS_KEY_RE.fullmatch(c)
                for c in v
            )
            and REQUIRED_LIST_COLUMNS.issubset(v)
        ),
        f'must include "idx"; built-ins: {", ".join(VALID_LIST_COLUMNS)}; '
        "any frontmatter key (e.g. author) may also be used; "
        f'"{ALL_PROPS_TOKEN}" expands to all frontmatter keys in use',
    ),
    "list.display": FieldSpec(
        str,
        lambda v: v in DISPLAY_MODES,
        "must be one of: title, body, full, both",
        choices=DISPLAY_MODES,
    ),
    "vault.path": FieldSpec(
        str,
        vault_path_allowed,
        "must be a directory under $HOME, outside sensitive dirs like ~/.ssh; "
        "set KODA_VAULT_PATH_OVERRIDE=1 to allow another location",
    ),
    "templates.empty_props": FieldSpec(bool, choices=("true", "false")),
    "exec.shell": FieldSpec(
        str,
        valid_exec_shell,
        f"must be an installed shell ({', '.join(EXEC_SHELL_ALLOWLIST)}) "
        "resolvable to an absolute path",
        choices=EXEC_SHELL_ALLOWLIST,
    ),
    "exec.confirm_remote": FieldSpec(bool, choices=("true", "false")),
}

ALL_KEYS: list[str] = list(_FIELD_SPECS.keys())


def key_choices(key: str) -> tuple[str, ...]:
    """Completion candidates for a config key value (empty if none)."""
    spec = _FIELD_SPECS.get(key)
    return spec.choices if spec and spec.choices else ()


_ENV_OVERRIDES: list[tuple[str, str, Callable[[str], Any]]] = [
    ("defaults.cmd", "KODA_DEFAULT_CMD", lambda v: v),
    ("vault.path", "KODA_VAULT_PATH", lambda v: v),
]


class ValidationError(ValueError):
    pass


class ConfigManager:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path if config_path is not None else resolve_config_path()

    def load(self) -> tuple[Config, dict[str, str]]:
        """Return ``(Config, {dotkey: 'default'|'file'|'env'})``."""
        cfg = Config()
        sources: dict[str, str] = {k: "default" for k in ALL_KEYS}

        if self.config_path.exists():
            try:
                with open(self.config_path, "rb") as f:
                    file_data = tomllib.load(f)
                for section, values in file_data.items():
                    if not isinstance(values, dict):
                        continue
                    for key, val in values.items():
                        dotkey = f"{section}.{key}"
                        if dotkey in _FIELD_SPECS:
                            setattr(cfg, _attr(dotkey), val)
                            sources[dotkey] = "file"
            except Exception as e:
                stderr_console.print(f"[yellow]Warning: could not read config: {e}[/yellow]")

        for dotkey, env_var, transform in _ENV_OVERRIDES:
            env_value = os.getenv(env_var)
            if env_value:
                setattr(cfg, _attr(dotkey), transform(env_value))
                sources[dotkey] = "env"

        return cfg, sources

    def read_raw(self) -> dict:
        if not self.config_path.exists():
            return {}
        try:
            with open(self.config_path, "rb") as f:
                return tomllib.load(f)
        except Exception as e:
            raise ValidationError(f"Could not read config file: {e}") from e

    def write_raw(self, data: dict) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(self.config_path.parent, 0o700)
        lines: list[str] = []
        for section, values in data.items():
            lines.append(f"[{section}]")
            for k, v in values.items():
                if isinstance(v, bool):
                    lines.append(f"{k} = {'true' if v else 'false'}")
                elif isinstance(v, list):
                    items = ", ".join(toml_basic_string(str(c)) for c in v)
                    lines.append(f"{k} = [{items}]")
                elif isinstance(v, str):
                    lines.append(f"{k} = {toml_basic_string(v)}")
                else:
                    lines.append(f"{k} = {v}")
            lines.append("")
        self.config_path.write_text("\n".join(lines), encoding="utf-8")
        os.chmod(self.config_path, 0o600)

    @staticmethod
    def coerce(key: str, raw: str) -> Any:
        spec = _FIELD_SPECS.get(key)
        typ = spec.type if spec else str
        try:
            if typ is bool:
                if raw.lower() in ("true", "1", "yes"):
                    return True
                if raw.lower() in ("false", "0", "no"):
                    return False
                raise ValueError(raw)
            if typ is list:
                parsed = json.loads(raw)
                if not isinstance(parsed, list):
                    raise ValueError(raw)
                return parsed
            return typ(raw)
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            raise ValidationError(
                f"Invalid value for {key!r}: {raw!r} (expected {typ.__name__})"
            ) from e

    @staticmethod
    def validate(key: str, value: Any) -> Any:
        spec = _FIELD_SPECS.get(key)
        if spec is None or spec.validator is None:
            return value
        if not spec.validator(value):
            raise ValidationError(f"Invalid value for {key!r}: {spec.error}")
        return value

    @staticmethod
    def default_for(key: str) -> Any:
        return getattr(Config(), _attr(key))

    @staticmethod
    def error_message(key: str) -> str:
        spec = _FIELD_SPECS.get(key)
        return spec.error if spec else ""

    @staticmethod
    def get(cfg: Config, key: str) -> Any:
        return getattr(cfg, _attr(key))
