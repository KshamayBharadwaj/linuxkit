"""Directory analysis and organization tools."""

from __future__ import annotations

import hashlib
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from linuxkit.auth import authorize_path, authorize_read
from linuxkit.config import LinuxKitConfig
from linuxkit.models import ToolResult

EXTENSION_BUCKETS = {
    ".jpg": "Images",
    ".jpeg": "Images",
    ".png": "Images",
    ".gif": "Images",
    ".webp": "Images",
    ".svg": "Images",
    ".mp4": "Videos",
    ".mkv": "Videos",
    ".avi": "Videos",
    ".mov": "Videos",
    ".mp3": "Audio",
    ".wav": "Audio",
    ".flac": "Audio",
    ".pdf": "Documents",
    ".doc": "Documents",
    ".docx": "Documents",
    ".txt": "Documents",
    ".md": "Documents",
    ".csv": "Documents",
    ".xlsx": "Documents",
    ".zip": "Archives",
    ".tar": "Archives",
    ".gz": "Archives",
    ".7z": "Archives",
    ".py": "Code",
    ".js": "Code",
    ".ts": "Code",
    ".html": "Code",
    ".css": "Code",
    ".json": "Code",
}


def analyze_directory(path: str, config: LinuxKitConfig) -> ToolResult:
    root = authorize_read(path, config)
    if not root.is_dir():
        return ToolResult(
            tool="analyze_directory",
            summary=f"'{path}' is not a directory.",
            data={"path": str(root)},
            warnings=["Expected a directory path."],
        )

    by_extension: dict[str, int] = defaultdict(int)
    by_bucket: dict[str, int] = defaultdict(int)
    age_buckets = {"last_7_days": 0, "last_30_days": 0, "last_year": 0, "older": 0}
    largest_files: list[dict] = []
    size_hashes: dict[str, list[str]] = defaultdict(list)
    now = datetime.now(timezone.utc)

    for item in root.rglob("*"):
        if not item.is_file():
            continue
        try:
            stat = item.stat()
        except OSError:
            continue

        ext = item.suffix.lower() or "(no extension)"
        by_extension[ext] += 1
        bucket = EXTENSION_BUCKETS.get(ext, "Other")
        by_bucket[bucket] += 1

        mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
        age_days = (now - mtime).days
        if age_days <= 7:
            age_buckets["last_7_days"] += 1
        elif age_days <= 30:
            age_buckets["last_30_days"] += 1
        elif age_days <= 365:
            age_buckets["last_year"] += 1
        else:
            age_buckets["older"] += 1

        rel = str(item.relative_to(root))
        largest_files.append({"path": rel, "size": stat.st_size})
        size_hashes[f"{stat.st_size}"].append(rel)

    largest_files.sort(key=lambda x: x["size"], reverse=True)
    duplicate_hints = [
        {"size": int(size), "files": files[:5], "count": len(files)}
        for size, files in size_hashes.items()
        if len(files) > 1
    ]
    duplicate_hints.sort(key=lambda x: x["count"], reverse=True)

    total_files = sum(by_extension.values())
    summary = (
        f"Analyzed {root}: {total_files} files across "
        f"{len(by_extension)} extension types."
    )
    return ToolResult(
        tool="analyze_directory",
        summary=summary,
        data={
            "path": str(root),
            "total_files": total_files,
            "by_extension": dict(sorted(by_extension.items(), key=lambda x: -x[1])[:20]),
            "by_category": dict(sorted(by_bucket.items(), key=lambda x: -x[1])),
            "age_buckets": age_buckets,
            "largest_files": largest_files[:10],
            "possible_duplicates_by_size": duplicate_hints[:5],
        },
    )


def organize_directory(
    path: str,
    rule: str,
    config: LinuxKitConfig,
    dry_run: bool = False,
) -> ToolResult:
    root = authorize_path(path, config, explicit=True)
    if not root.is_dir():
        return ToolResult(
            tool="organize_directory",
            summary=f"'{path}' is not a directory.",
            data={"path": str(root), "rule": rule},
            warnings=["Expected a directory path."],
        )

    rule = rule.lower().strip()
    if rule not in {"by_extension", "by_date", "flatten"}:
        return ToolResult(
            tool="organize_directory",
            summary=f"Unknown rule: {rule}",
            data={"path": str(root), "rule": rule},
            warnings=["Supported rules: by_extension, by_date, flatten."],
        )

    moved: list[dict] = []
    skipped: list[dict] = []

    if rule == "flatten":
        _organize_flatten(root, config, dry_run, moved, skipped)
    elif rule == "by_extension":
        _organize_by_extension(root, config, dry_run, moved, skipped)
    elif rule == "by_date":
        _organize_by_date(root, config, dry_run, moved, skipped)

    action = "Would move" if dry_run else "Moved"
    summary = f"{action} {len(moved)} item(s), skipped {len(skipped)} under {root} using rule '{rule}'."
    return ToolResult(
        tool="organize_directory",
        summary=summary,
        data={
            "path": str(root),
            "rule": rule,
            "dry_run": dry_run,
            "moved": moved,
            "skipped": skipped,
        },
    )


def _organize_by_extension(
    root: Path,
    config: LinuxKitConfig,
    dry_run: bool,
    moved: list[dict],
    skipped: list[dict],
) -> None:
    for item in list(root.iterdir()):
        if not item.is_file():
            skipped.append({"path": str(item), "reason": "not a file"})
            continue
        bucket = EXTENSION_BUCKETS.get(item.suffix.lower(), "Other")
        dest_dir = authorize_path(str(root / bucket), config, explicit=True)
        dest = dest_dir / item.name
        if dest.exists():
            skipped.append({"path": str(item), "reason": f"destination exists: {dest}"})
            continue
        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(dest))
        moved.append({"source": str(item), "destination": str(dest), "category": bucket})


def _organize_by_date(
    root: Path,
    config: LinuxKitConfig,
    dry_run: bool,
    moved: list[dict],
    skipped: list[dict],
) -> None:
    for item in list(root.iterdir()):
        if not item.is_file():
            skipped.append({"path": str(item), "reason": "not a file"})
            continue
        mtime = datetime.fromtimestamp(item.stat().st_mtime, tz=timezone.utc)
        folder = mtime.strftime("%Y/%m")
        dest_dir = authorize_path(str(root / folder), config, explicit=True)
        dest = dest_dir / item.name
        if dest.exists():
            skipped.append({"path": str(item), "reason": f"destination exists: {dest}"})
            continue
        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(dest))
        moved.append({"source": str(item), "destination": str(dest), "date_folder": folder})


def _organize_flatten(
    root: Path,
    config: LinuxKitConfig,
    dry_run: bool,
    moved: list[dict],
    skipped: list[dict],
) -> None:
    for item in root.rglob("*"):
        if not item.is_file() or item.parent == root:
            continue
        dest = root / item.name
        if dest.exists():
            stem = item.stem
            suffix = item.suffix
            counter = 1
            while dest.exists():
                dest = root / f"{stem}_{counter}{suffix}"
                counter += 1
        dest = authorize_path(str(dest), config, explicit=True)
        if not dry_run:
            shutil.move(str(item), str(dest))
        moved.append({"source": str(item), "destination": str(dest)})


def _file_hash(path: Path, max_bytes: int = 65536) -> str:
    h = hashlib.md5()
    with path.open("rb") as handle:
        h.update(handle.read(max_bytes))
    return h.hexdigest()
