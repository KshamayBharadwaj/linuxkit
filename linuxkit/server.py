"""LinuxKit MCP server entry point."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from linuxkit.config import LinuxKitConfig
from linuxkit.models import ToolResult
from linuxkit.tools.directories import (
    create_directory as _create_directory,
    delete_path as _delete_path,
    get_path_info as _get_path_info,
    list_directory as _list_directory,
    move_path as _move_path,
    rename_path as _rename_path,
)
from linuxkit.tools.monitor import (
    get_cpu_usage as _get_cpu_usage,
    get_disk_usage as _get_disk_usage,
    get_memory_usage as _get_memory_usage,
    get_system_overview as _get_system_overview,
    list_top_processes as _list_top_processes,
)
from linuxkit.tools.organize import analyze_directory as _analyze_directory
from linuxkit.tools.organize import organize_directory as _organize_directory

mcp = FastMCP(
    name="LinuxKit",
    instructions=(
        "LinuxKit provides beginner-friendly Linux system monitoring and directory management. "
        "It returns structured JSON with summaries so you can explain results clearly. "
        "File operations respect path allowlists in config.yaml."
    ),
)

_config: LinuxKitConfig | None = None


def get_config() -> LinuxKitConfig:
    global _config
    if _config is None:
        _config = LinuxKitConfig.load()
    return _config


def _dump(result: ToolResult) -> dict[str, Any]:
    return result.model_dump(mode="json")


@mcp.tool
def get_system_overview() -> dict[str, Any]:
    """Get a high-level system health snapshot: hostname, uptime, load, CPU count, memory and disk summary."""
    return _dump(_get_system_overview())


@mcp.tool
def get_cpu_usage(interval: float = 1.0) -> dict[str, Any]:
    """Get current CPU usage as total and per-core percentages.

    Args:
        interval: Seconds to sample CPU usage (default 1.0).
    """
    return _dump(_get_cpu_usage(interval=interval))


@mcp.tool
def get_memory_usage() -> dict[str, Any]:
    """Get RAM and swap usage statistics."""
    return _dump(_get_memory_usage())


@mcp.tool
def get_disk_usage() -> dict[str, Any]:
    """List all mounted partitions with used/free space."""
    return _dump(_get_disk_usage())


@mcp.tool
def list_top_processes(sort_by: str = "cpu", limit: int = 10) -> dict[str, Any]:
    """List the top processes by CPU or memory usage.

    Args:
        sort_by: Sort key — 'cpu' or 'memory'.
        limit: Number of processes to return (max 50).
    """
    return _dump(_list_top_processes(sort_by=sort_by, limit=limit))


@mcp.tool
def list_directory(path: str, depth: int = 1) -> dict[str, Any]:
    """List files and folders in a directory with size and modified date.

    Args:
        path: Directory path to list (must be authorized).
        depth: How many levels deep to recurse (default 1).
    """
    return _dump(_list_directory(path, get_config(), depth=depth))


@mcp.tool
def create_directory(path: str, parents: bool = True) -> dict[str, Any]:
    """Create a new directory.

    Args:
        path: Directory path to create.
        parents: Create parent directories if needed (default True).
    """
    return _dump(_create_directory(path, get_config(), parents=parents))


@mcp.tool
def rename_path(source: str, new_name: str) -> dict[str, Any]:
    """Rename a file or folder (same parent directory).

    Args:
        source: Path to the file or folder.
        new_name: New name (not a full path).
    """
    return _dump(_rename_path(source, new_name, get_config()))


@mcp.tool
def move_path(source: str, destination: str) -> dict[str, Any]:
    """Move a file or folder to a new location.

    Args:
        source: Source path.
        destination: Destination path or directory.
    """
    return _dump(_move_path(source, destination, get_config()))


@mcp.tool
def delete_path(path: str, recursive: bool = False) -> dict[str, Any]:
    """Delete a file or directory.

    Args:
        path: Path to delete.
        recursive: If True, delete directory contents recursively.
    """
    return _dump(_delete_path(path, get_config(), recursive=recursive))


@mcp.tool
def get_path_info(path: str) -> dict[str, Any]:
    """Get detailed info about a file or directory: size, counts, extension breakdown."""
    return _dump(_get_path_info(path, get_config()))


@mcp.tool
def analyze_directory(path: str) -> dict[str, Any]:
    """Analyze a directory: file types, categories, age buckets, largest files, duplicate hints."""
    return _dump(_analyze_directory(path, get_config()))


@mcp.tool
def organize_directory(path: str, rule: str, dry_run: bool = False) -> dict[str, Any]:
    """Organize files in a directory using a rule.

    Args:
        path: Directory to organize.
        rule: One of 'by_extension', 'by_date', or 'flatten'.
        dry_run: If True, preview moves without executing them.
    """
    return _dump(_organize_directory(path, rule, get_config(), dry_run=dry_run))


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
