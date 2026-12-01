"""
Bounded, read-only metadata analysis for an explicitly selected folder.

This module does not search file contents, follow symbolic links, or modify files.
"""

from __future__ import annotations

import os
import stat
import time
from pathlib import Path


FILE_CATEGORIES = {
    "images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".svg", ".ico"},
    "videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".mpeg", ".mpg"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "documents": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".rtf", ".csv", ".md"},
    "archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "code": {".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".php", ".json", ".xml", ".yaml", ".yml"},
}


def is_reparse_point(path: Path) -> bool:
    """Return true for symbolic links and Windows reparse points."""
    try:
        if path.is_symlink():
            return True
        is_junction = getattr(path, "is_junction", None)
        if callable(is_junction) and is_junction():
            return True
        file_stat = path.stat(follow_symlinks=False)
        return bool(getattr(file_stat, "st_file_attributes", 0) & 0x400)
    except (PermissionError, OSError):
        return True


def _has_reparse_component(path: Path) -> bool:
    candidate = path if path.is_absolute() else Path.cwd() / path
    current = Path(candidate.anchor)
    try:
        if current.exists() and is_reparse_point(current):
            return True
    except (PermissionError, OSError):
        return True

    for part in candidate.parts[1:]:
        if part == "..":
            if is_reparse_point(current):
                return True
            current = current.parent
            continue
        if part in ("", "."):
            continue

        current = current / part
        try:
            if current.exists() or current.is_symlink():
                if is_reparse_point(current):
                    return True
        except (PermissionError, OSError):
            return True

    return False


def validate_analysis_path(folder_path: str, allowed_roots: list[Path]) -> dict:
    if not isinstance(folder_path, str) or not folder_path.strip():
        return {"success": False, "error": "folder_path must be a non-empty string."}
    if not isinstance(allowed_roots, (list, tuple)) or not allowed_roots:
        return {
            "success": False,
            "error": "At least one allowed root must be configured.",
            "error_code": "allowed_roots_required",
        }

    try:
        candidate = Path(folder_path).expanduser()
        if not candidate.is_absolute():
            candidate = Path.cwd() / candidate
        if _has_reparse_component(candidate):
            return {
                "success": False,
                "error": "Folders reached through symbolic links or reparse points are not allowed.",
                "error_code": "unsafe_reparse_point",
            }
        folder = candidate.resolve(strict=True)
    except FileNotFoundError:
        return {
            "success": False,
            "error": "Folder does not exist.",
            "error_code": "not_found",
        }
    except PermissionError as error:
        return {
            "success": False,
            "error": f"Permission denied while accessing folder: {error}",
            "error_code": "permission_denied",
        }
    except OSError as error:
        return {
            "success": False,
            "error": f"Unable to access folder: {error}",
            "error_code": "access_error",
        }

    if not folder.is_dir():
        return {
            "success": False,
            "error": "Specified path is not a directory.",
            "error_code": "not_directory",
        }

    normalized_roots = []
    for allowed_root in allowed_roots:
        try:
            root = Path(allowed_root).expanduser()
            if _has_reparse_component(root):
                continue
            normalized_roots.append(root.resolve(strict=True))
        except (FileNotFoundError, PermissionError, OSError, TypeError):
            continue

    matching_roots = [
        root for root in normalized_roots
        if folder == root or root in folder.parents
    ]
    if not matching_roots:
        return {
            "success": False,
            "error": "Folder is outside the allowed IntelliOS workspace or user directories.",
            "error_code": "outside_allowed_roots",
        }

    allowed_root = max(matching_roots, key=lambda root: len(root.parts))
    return {
        "success": True,
        "folder": folder,
        "allowed_root": allowed_root,
    }


def classify_extension(extension: str) -> str:
    extension = extension.lower()
    for category, extensions in FILE_CATEGORIES.items():
        if extension in extensions:
            return category
    return "other"


def analyze_folder_metadata(
    folder_path: str,
    allowed_roots: list[Path],
    max_depth: int = 3,
    max_items: int = 5000,
    max_execution_seconds: float = 5.0,
):
    start_time = time.perf_counter()

    if isinstance(max_depth, bool) or not isinstance(max_depth, int):
        return {"success": False, "error": "max_depth must be an integer."}
    if isinstance(max_items, bool) or not isinstance(max_items, int):
        return {"success": False, "error": "max_items must be an integer."}
    if isinstance(max_execution_seconds, bool) or not isinstance(max_execution_seconds, (int, float)):
        return {"success": False, "error": "max_execution_seconds must be numeric."}
    if max_depth < 1 or max_depth > 10:
        return {"success": False, "error": "max_depth must be between 1 and 10."}
    if max_items < 1 or max_items > 100000:
        return {"success": False, "error": "max_items must be between 1 and 100000."}
    if not 0.01 <= max_execution_seconds <= 60:
        return {"success": False, "error": "max_execution_seconds must be between 0.01 and 60."}

    validation = validate_analysis_path(folder_path, allowed_roots)
    if not validation["success"]:
        return validation

    root = validation["folder"]
    counts = {"files": 0, "folders": 0, "empty_files": 0, "empty_folders": 0}
    categories = {name: 0 for name in [*FILE_CATEGORIES.keys(), "other"]}
    extensions = {}
    skipped_items = 0
    processed_items = 0
    limit_reasons = set()
    deadline = start_time + max_execution_seconds
    pending_directories = [(root, 0)]

    while pending_directories:
        if time.perf_counter() >= deadline:
            limit_reasons.add("execution_time")
            break

        current, depth = pending_directories.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    if processed_items >= max_items:
                        limit_reasons.add("max_items")
                        break
                    if time.perf_counter() >= deadline:
                        limit_reasons.add("execution_time")
                        break

                    processed_items += 1
                    entry_path = Path(entry.path)
                    if is_reparse_point(entry_path):
                        skipped_items += 1
                        continue

                    try:
                        entry_stat = entry.stat(follow_symlinks=False)
                    except (PermissionError, FileNotFoundError, OSError):
                        skipped_items += 1
                        continue

                    if stat.S_ISDIR(entry_stat.st_mode):
                        if depth >= max_depth:
                            limit_reasons.add("max_depth")
                            continue

                        counts["folders"] += 1
                        pending_directories.append((entry_path, depth + 1))
                        try:
                            with os.scandir(entry_path) as child_entries:
                                if next(child_entries, None) is None:
                                    counts["empty_folders"] += 1
                        except (PermissionError, OSError):
                            skipped_items += 1
                        continue

                    if not stat.S_ISREG(entry_stat.st_mode):
                        skipped_items += 1
                        continue

                    counts["files"] += 1
                    if entry_stat.st_size == 0:
                        counts["empty_files"] += 1

                    extension = entry_path.suffix.lower() or "[no extension]"
                    extension_entry = extensions.setdefault(
                        extension,
                        {"extension": extension, "file_count": 0},
                    )
                    extension_entry["file_count"] += 1
                    categories[classify_extension(entry_path.suffix.lower())] += 1
        except (PermissionError, FileNotFoundError, OSError):
            skipped_items += 1

        if limit_reasons:
            break

    extension_list = sorted(
        extensions.values(),
        key=lambda item: (-item["file_count"], item["extension"]),
    )

    limit_reached = bool(limit_reasons)
    return {
        "success": True,
        "folder_path": str(root),
        "counts": counts,
        "file_categories": categories,
        "extensions": extension_list,
        "unique_extensions": len(extension_list),
        "processed_items": processed_items,
        "max_items": max_items,
        "max_depth": max_depth,
        "max_execution_seconds": max_execution_seconds,
        "limit_reached": limit_reached,
        "limit_reasons": sorted(limit_reasons),
        "scan_status": "limited" if limit_reached else "completed",
        "skipped_items": skipped_items,
        "execution_time_seconds": round(time.perf_counter() - start_time, 3),
        "read_only": True,
        "action_taken": "Read-only folder metadata scan. No files or folders were modified.",
    }
