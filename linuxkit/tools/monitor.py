"""Linux system monitoring tools."""

from __future__ import annotations

import os
import socket
import time
from datetime import timedelta

import psutil

from linuxkit.models import ToolResult


def _bytes_human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def get_system_overview() -> ToolResult:
    boot = psutil.boot_time()
    uptime_seconds = time.time() - boot
    uptime = str(timedelta(seconds=int(uptime_seconds)))
    mem = psutil.virtual_memory()
    root_disk = psutil.disk_usage("/")

    data = {
        "hostname": socket.gethostname(),
        "platform": f"{os.uname().sysname} {os.uname().release}",
        "uptime": uptime,
        "uptime_seconds": int(uptime_seconds),
        "load_average": list(os.getloadavg()),
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "memory": {
            "total": mem.total,
            "used": mem.used,
            "free": mem.available,
            "percent": mem.percent,
            "total_human": _bytes_human(mem.total),
            "used_human": _bytes_human(mem.used),
        },
        "root_disk": {
            "total": root_disk.total,
            "used": root_disk.used,
            "free": root_disk.free,
            "percent": root_disk.percent,
            "total_human": _bytes_human(root_disk.total),
            "used_human": _bytes_human(root_disk.used),
        },
    }
    summary = (
        f"{data['hostname']} — uptime {uptime}, "
        f"CPU load {data['load_average'][0]:.2f}, "
        f"memory {mem.percent:.0f}% used, "
        f"disk {root_disk.percent:.0f}% used."
    )
    return ToolResult(tool="get_system_overview", summary=summary, data=data)


def get_cpu_usage(interval: float = 1.0) -> ToolResult:
    per_cpu = psutil.cpu_percent(interval=interval, percpu=True)
    total = psutil.cpu_percent(interval=0)
    data = {
        "total_percent": total,
        "per_core_percent": per_cpu,
        "core_count": len(per_cpu),
    }
    summary = f"CPU usage: {total:.1f}% total across {len(per_cpu)} cores."
    return ToolResult(tool="get_cpu_usage", summary=summary, data=data)


def get_memory_usage() -> ToolResult:
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()
    data = {
        "ram": {
            "total": mem.total,
            "available": mem.available,
            "used": mem.used,
            "percent": mem.percent,
            "total_human": _bytes_human(mem.total),
            "used_human": _bytes_human(mem.used),
        },
        "swap": {
            "total": swap.total,
            "used": swap.used,
            "free": swap.free,
            "percent": swap.percent,
            "total_human": _bytes_human(swap.total),
            "used_human": _bytes_human(swap.used),
        },
    }
    summary = f"RAM: {mem.percent:.0f}% used ({_bytes_human(mem.used)} / {_bytes_human(mem.total)})."
    if swap.total:
        summary += f" Swap: {swap.percent:.0f}% used."
    return ToolResult(tool="get_memory_usage", summary=summary, data=data)


def get_disk_usage() -> ToolResult:
    partitions: list[dict] = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except PermissionError:
            continue
        partitions.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
                "total_human": _bytes_human(usage.total),
                "used_human": _bytes_human(usage.used),
            }
        )
    summary = f"Found {len(partitions)} mounted partition(s)."
    return ToolResult(tool="get_disk_usage", summary=summary, data={"partitions": partitions})


def list_top_processes(sort_by: str = "cpu", limit: int = 10) -> ToolResult:
    sort_by = sort_by.lower()
    if sort_by not in {"cpu", "memory"}:
        sort_by = "cpu"

    processes: list[dict] = []
    for proc in psutil.process_iter(["pid", "name", "username", "cpu_percent", "memory_percent", "memory_info"]):
        try:
            info = proc.info
            processes.append(
                {
                    "pid": info["pid"],
                    "name": info["name"],
                    "user": info["username"],
                    "cpu_percent": info["cpu_percent"] or 0.0,
                    "memory_percent": round(info["memory_percent"] or 0.0, 2),
                    "memory_rss": info["memory_info"].rss if info["memory_info"] else 0,
                    "memory_rss_human": _bytes_human(info["memory_info"].rss if info["memory_info"] else 0),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    key = "cpu_percent" if sort_by == "cpu" else "memory_percent"
    processes.sort(key=lambda p: p[key], reverse=True)
    top = processes[: max(1, min(limit, 50))]

    summary = f"Top {len(top)} processes by {sort_by}."
    return ToolResult(tool="list_top_processes", summary=summary, data={"sort_by": sort_by, "processes": top})
