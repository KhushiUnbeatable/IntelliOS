"""
Bounded, read-only ranking and empty-item analysis for selected folders.
"""

from __future__ import annotations

import os
import stat
import time
from pathlib import Path

from backend.os_modules.folder_metadata_analysis import (
    is_reparse_point,
    validate_analysis_path,
)


def validate_root(folder_path: str, allowed_roots: list[Path]) -> dict:
    return validate_analysis_path(folder_path, allowed_roots)


def _is_reparse_point(path: Path) -> bool:
    return is_reparse_point(path)


def analyze_file_ranking(
    folder_path: str,
    allowed_roots: list[Path],
    result_limit: int = 20,
    max_items: int = 10000,
):
    start_time = time.perf_counter()

    if isinstance(result_limit, bool) or not isinstance(result_limit, int):
        return {"success": False, "error": "result_limit must be an integer."}
    if isinstance(max_items, bool) or not isinstance(max_items, int):
        return {"success": False, "error": "max_items must be an integer."}
    if not 1 <= result_limit <= 100:
        return {"success": False, "error": "result_limit must be between 1 and 100."}
    if not 1 <= max_items <= 100000:
        return {"success": False, "error": "max_items must be between 1 and 100000."}

    validation = validate_root(folder_path, allowed_roots)
    if not validation["success"]:
        return validation

    root = validation["folder"]
    largest_files = []
    empty_files = []
    folder_sizes = {}
    skipped_items = 0
    scanned_files = 0
    scanned_directories = 0
    limit_reached = False

    def handle_walk_error(error):
        nonlocal skipped_items
        skipped_items += 1

    try:
        for current_root, directory_names, file_names in os.walk(
            root,
            topdown=True,
            onerror=handle_walk_error,
            followlinks=False,
        ):
            current = Path(current_root)
            safe_directories = []

            for name in directory_names:
                if scanned_files + scanned_directories >= max_items:
                    limit_reached = True
                    break

                directory = current / name
                try:
                    if _is_reparse_point(directory):
                        skipped_items += 1
                        continue

                    safe_directories.append(name)
                    scanned_directories += 1
                    folder_sizes.setdefault(directory, 0)
                except (PermissionError, OSError):
                    skipped_items += 1

            directory_names[:] = safe_directories
            if limit_reached:
                break

            for name in file_names:
                if scanned_files + scanned_directories >= max_items:
                    limit_reached = True
                    break

                file_path = current / name
                try:
                    if _is_reparse_point(file_path):
                        skipped_items += 1
                        continue

                    file_stat = file_path.stat(follow_symlinks=False)
                    if not stat.S_ISREG(file_stat.st_mode):
                        skipped_items += 1
                        continue

                    scanned_files += 1
                    size_bytes = file_stat.st_size

                    file_info = {
                        "name": name,
                        "path": str(file_path),
                        "size_bytes": size_bytes,
                        "size_mb": round(size_bytes / (1024 * 1024), 2),
                    }
                    largest_files.append(file_info)

                    if size_bytes == 0:
                        empty_files.append(file_info)

                    ancestor = current
                    while True:
                        if ancestor == root:
                            break
                        folder_sizes[ancestor] = folder_sizes.get(ancestor, 0) + size_bytes
                        if ancestor.parent == ancestor:
                            break
                        ancestor = ancestor.parent
                except (PermissionError, FileNotFoundError, OSError):
                    skipped_items += 1

            if limit_reached:
                break
    except OSError as error:
        return {"success": False, "folder_path": str(root), "error": f"Scan failed: {error}"}

    largest_files.sort(key=lambda item: item["size_bytes"], reverse=True)
    largest_folders = []
    for folder, size_bytes in folder_sizes.items():
        largest_folders.append({
            "name": folder.name,
            "path": str(folder),
            "size_bytes": size_bytes,
            "size_mb": round(size_bytes / (1024 * 1024), 2),
        })
    largest_folders.sort(key=lambda item: item["size_bytes"], reverse=True)

    return {
        "success": True,
        "folder_path": str(root),
        "largest_files": largest_files[:result_limit],
        "largest_folders": largest_folders[:result_limit],
        "empty_files": empty_files[:result_limit],
        "empty_file_count": len(empty_files),
        "scanned_files": scanned_files,
        "scanned_directories": scanned_directories,
        "skipped_items": skipped_items,
        "limit_reached": limit_reached,
        "result_limit": result_limit,
        "max_items": max_items,
        "execution_time_seconds": round(time.perf_counter() - start_time, 3),
        "read_only": True,
        "action_taken": "Read-only file and folder ranking. No files or folders were modified.",
    }


def _project_ranking_wrapper(result_limit=20, largest="files"):
    project_root = Path(__file__).resolve().parents[2]
    result = analyze_file_ranking(
        str(project_root),
        allowed_roots=[project_root],
        result_limit=result_limit,
        max_items=10000,
    )
    if not result["success"]:
        return result
    if largest == "folders":
        return {
            "success": True,
            "folder_path": result["folder_path"],
            "largest_folders": result["largest_folders"],
            "scanned_directories": result["scanned_directories"],
            "limit_reached": result["limit_reached"],
            "read_only": True,
        }
    return {
        "success": True,
        "folder_path": result["folder_path"],
        "largest_files": result["largest_files"],
        "scanned_files": result["scanned_files"],
        "limit_reached": result["limit_reached"],
        "read_only": True,
    }


def get_largest_files(result_limit=20):
    """Conversational wrapper: ranks files in the IntelliOS workspace only."""
    return _project_ranking_wrapper(result_limit=result_limit, largest="files")


def get_largest_folders(result_limit=20):
    """Conversational wrapper: ranks folders in the IntelliOS workspace only."""
    return _project_ranking_wrapper(result_limit=result_limit, largest="folders")
