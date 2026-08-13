"""Configuration loading for LinuxKit."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_BLOCKED = ["/", "/etc", "/usr", "/bin", "/sbin", "/var", "/sys", "/proc", "/dev", "/boot", "/lib", "/lib64"]


@dataclass
class LinuxKitConfig:
    allowed_paths: list[str] = field(default_factory=lambda: [str(Path.home())])
    blocked_paths: list[str] = field(default_factory=lambda: list(DEFAULT_BLOCKED))
    max_tree_depth: int = 8
    max_list_entries: int = 500

    @classmethod
    def load(cls, config_path: str | Path | None = None) -> LinuxKitConfig:
        path = _resolve_config_path(config_path)
        if path is None or not path.exists():
            return cls()

        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}

        return cls(
            allowed_paths=[str(p) for p in raw.get("allowed_paths", cls().allowed_paths)],
            blocked_paths=[str(p) for p in raw.get("blocked_paths", cls().blocked_paths)],
            max_tree_depth=int(raw.get("max_tree_depth", 8)),
            max_list_entries=int(raw.get("max_list_entries", 500)),
        )


def _resolve_config_path(config_path: str | Path | None) -> Path | None:
    if config_path is not None:
        return Path(config_path).expanduser().resolve()

    env_path = os.environ.get("LINUXKIT_CONFIG")
    if env_path:
        return Path(env_path).expanduser().resolve()

    candidates = [
        Path.cwd() / "config.yaml",
        Path.cwd() / "config.yml",
        Path.home() / ".config" / "linuxkit" / "config.yaml",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None
