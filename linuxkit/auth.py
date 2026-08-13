"""Path authorization for LinuxKit file operations."""

from __future__ import annotations

from pathlib import Path

from linuxkit.config import LinuxKitConfig


class AuthorizationError(PermissionError):
    """Raised when a path is not authorized."""


def _resolve(path: str | Path) -> Path:
    return Path(path).expanduser().resolve()


def _is_blocked(resolved: Path, blocked: list[str]) -> bool:
    for blocked_path in blocked:
        blocked_resolved = _resolve(blocked_path)
        if resolved == blocked_resolved:
            return True
        # Filesystem root blocks only itself, not every path on the system
        if blocked_resolved == Path("/"):
            continue
        try:
            resolved.relative_to(blocked_resolved)
            return True
        except ValueError:
            continue
    return False


def _is_allowed(resolved: Path, allowed: list[str]) -> bool:
    for allowed_path in allowed:
        allowed_resolved = _resolve(allowed_path)
        if resolved == allowed_resolved:
            return True
        try:
            resolved.relative_to(allowed_resolved)
            return True
        except ValueError:
            continue
    return False


def authorize_path(path: str | Path, config: LinuxKitConfig, *, explicit: bool = True) -> Path:
    """Validate that operations on `path` are permitted."""
    resolved = _resolve(path)

    if _is_blocked(resolved, config.blocked_paths):
        raise AuthorizationError(
            f"Path '{path}' is blocked by configuration. System paths cannot be modified."
        )

    if explicit or _is_allowed(resolved, config.allowed_paths):
        return resolved

    raise AuthorizationError(
        f"Path '{path}' is not authorized. Add it to allowed_paths in config.yaml "
        "or pass an explicit path under an allowed directory."
    )


def authorize_read(path: str | Path, config: LinuxKitConfig) -> Path:
    """Allow reads for allowed paths; explicit paths under home are OK."""
    resolved = _resolve(path)

    if _is_blocked(resolved, config.blocked_paths):
        raise AuthorizationError(f"Path '{path}' is blocked.")

    if _is_allowed(resolved, config.allowed_paths):
        return resolved

    # Allow reading under user home by default for monitoring/listing
    home = Path.home().resolve()
    try:
        resolved.relative_to(home)
        return resolved
    except ValueError:
        pass

    raise AuthorizationError(
        f"Path '{path}' is not authorized for reading. Add it to allowed_paths in config.yaml."
    )
