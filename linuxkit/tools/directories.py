"""Directory management tools."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from linuxkit.auth import AuthorizationError, authorize_path, authorize_read
from linuxkit.config import LinuxKitConfig
from linuxkit.models import ToolResult


def _entry_info(path: Path) -> dict:
    stat = path.stat()
    return {
        "name": path.name,
        "path": str(path),
        "type": "directory" if path.is_dir() else "file",
        "size": stat.st_size if path.is_file() else None,
        "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }


def list_directory(path: str, config: LinuxKitConfig, depth: int = 1) -> ToolResult:
    root = authorize_read(path, config)
    if not root.is_dir():
        return ToolResult(
            tool="list_directory",
            summary=f"'{path}' is not a directory.",
            data={"entries": []},
            warnings=["Path is a file, not a directory."],
        )

    depth = max(1, min(depth, config.max_tree_depth))
    entries: list[dict] = []

    def walk(current: Path, current_depth: int) -> None:
        if len(entries) >= config.max_list_entries:
            return
        try:
            children = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            return
        for child in children:
            if len(entries) >= config.max_list_entries:
                break
            entry = _entry_info(child)
            entry["depth"] = current_depth
            entries.append(entry)
            if child.is_dir() and current_depth < depth:
                walk(child, current_depth + 1)

    walk(root, 1)
    truncated = len(entries) >= config.max_list_entries
    summary = f"Listed {len(entries)} item(s) in {root}."
    warnings = ["Results truncated at max_list_entries limit."] if truncated else []
    return ToolResult(
        tool="list_directory",
        summary=summary,
        data={"path": str(root), "depth": depth, "entries": entries, "truncated": truncated},
        warnings=warnings,
    )


def create_directory(path: str, config: LinuxKitConfig, parents: bool = True) -> ToolResult:
    target = authorize_path(path, config, explicit=True)
    if target.exists():
        return ToolResult(
            tool="create_directory",
            summary=f"Directory already exists: {target}",
            data={"path": str(target), "created": False},
        )
    target.mkdir(parents=parents, exist_ok=False)
    return ToolResult(
        tool="create_directory",
        summary=f"Created directory: {target}",
        data={"path": str(target), "created": True, "parents": parents},
    )


def rename_path(source: str, new_name: str, config: LinuxKitConfig) -> ToolResult:
    src = authorize_path(source, config, explicit=True)
    if not src.exists():
        raise AuthorizationError(f"Source does not exist: {source}")
    dest = authorize_path(str(src.parent / new_name), config, explicit=True)
    src.rename(dest)
    return ToolResult(
        tool="rename_path",
        summary=f"Renamed {src.name} to {dest.name}",
        data={"source": str(src), "destination": str(dest)},
    )


def move_path(source: str, destination: str, config: LinuxKitConfig) -> ToolResult:
    src = authorize_path(source, config, explicit=True)
    dest = authorize_path(destination, config, explicit=True)
    if not src.exists():
        raise AuthorizationError(f"Source does not exist: {source}")
    if dest.exists() and dest.is_dir():
        dest = dest / src.name
        dest = authorize_path(str(dest), config, explicit=True)
    shutil.move(str(src), str(dest))
    return ToolResult(
        tool="move_path",
        summary=f"Moved {src} to {dest}",
        data={"source": str(src), "destination": str(dest)},
    )


def delete_path(path: str, config: LinuxKitConfig, recursive: bool = False) -> ToolResult:
    target = authorize_path(path, config, explicit=True)
    if not target.exists():
        return ToolResult(
            tool="delete_path",
            summary=f"Path does not exist: {target}",
            data={"path": str(target), "deleted": False},
        )
    if target.is_dir():
        if recursive:
            shutil.rmtree(target)
        else:
            target.rmdir()
    else:
        target.unlink()
    return ToolResult(
        tool="delete_path",
        summary=f"Deleted: {target}",
        data={"path": str(target), "deleted": True, "recursive": recursive},
    )


def get_path_info(path: str, config: LinuxKitConfig) -> ToolResult:
    root = authorize_read(path, config)
    if not root.exists():
        return ToolResult(
            tool="get_path_info",
            summary=f"Path does not exist: {path}",
            data={"path": str(root), "exists": False},
        )

    if root.is_file():
        stat = root.stat()
        return ToolResult(
            tool="get_path_info",
            summary=f"File {root.name}: {_human(stat.st_size)}",
            data={
                "path": str(root),
                "type": "file",
                "size": stat.st_size,
                "size_human": _human(stat.st_size),
                "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            },
        )

    file_count = 0
    dir_count = 0
    total_size = 0
    extensions: dict[str, int] = {}

    for item in root.rglob("*"):
        if item.is_file():
            file_count += 1
            total_size += item.stat().st_size
            ext = item.suffix.lower() or "(no extension)"
            extensions[ext] = extensions.get(ext, 0) + 1
        elif item.is_dir():
            dir_count += 1

    top_ext = sorted(extensions.items(), key=lambda x: x[1], reverse=True)[:10]
    summary = (
        f"Directory {root.name}: {file_count} files, {dir_count} subdirs, "
        f"total size {_human(total_size)}."
    )
    return ToolResult(
        tool="get_path_info",
        summary=summary,
        data={
            "path": str(root),
            "type": "directory",
            "file_count": file_count,
            "directory_count": dir_count,
            "total_size": total_size,
            "total_size_human": _human(total_size),
            "top_extensions": dict(top_ext),
        },
    )


def _human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"
