
"""
IntelliOS - Junk and Temporary File Detection

Read-only candidate detection.
No files or folders are deleted or modified.
"""

import os
import stat
import time
from pathlib import Path
from collections import defaultdict

from backend.os_modules.folder_metadata_analysis import (
    is_reparse_point,
    validate_analysis_path,
)


JUNK_EXTENSIONS = {
    ".tmp": "temporary",
    ".temp": "temporary",
    ".bak": "backup",
    ".old": "backup",
    ".cache": "cache",
    ".pyc": "cache",
    ".pyo": "cache",
    ".log": "log"
}

JUNK_DIRECTORY_NAMES = {
    "temp",
    "tmp",
    "__pycache__",
    ".cache"
}


def bytes_to_mb(size_bytes):
    return round(size_bytes / (1024 * 1024), 2)


def _default_allowed_roots():
    roots = [Path(__file__).resolve().parents[2]]
    for key in ("USERPROFILE", "PUBLIC"):
        value = os.environ.get(key)
        if value:
            roots.append(Path(value))
    try:
        from backend.os_modules.storage_inventory import get_storage_inventory

        inventory = get_storage_inventory()
        if inventory.get("success"):
            roots.extend(
                Path(drive["mountpoint"])
                for drive in inventory.get("drives", [])
                if isinstance(drive.get("mountpoint"), str) and drive["mountpoint"]
            )
    except (OSError, ValueError):
        pass
    return roots


def detect_junk_files(
    folder_path,
    result_limit=200,
    max_items=10000,
    max_depth=10,
    max_execution_seconds=5.0,
    allowed_roots=None,
):

    start_time = time.perf_counter()

    try:
        if not isinstance(folder_path, (str, os.PathLike)):
            raise TypeError("Folder path must be a string or PathLike.")

        if not str(folder_path).strip():
            raise ValueError("Folder path cannot be empty.")

        if isinstance(result_limit, bool) or not isinstance(result_limit, int):
            raise TypeError("result_limit must be an integer.")

        if not 1 <= result_limit <= 1000:
            raise ValueError("result_limit must be between 1 and 1000.")
        if isinstance(max_items, bool) or not isinstance(max_items, int):
            raise TypeError("max_items must be an integer.")
        if not 1 <= max_items <= 100000:
            raise ValueError("max_items must be between 1 and 100000.")
        if isinstance(max_depth, bool) or not isinstance(max_depth, int):
            raise TypeError("max_depth must be an integer.")
        if not 1 <= max_depth <= 20:
            raise ValueError("max_depth must be between 1 and 20.")
        if isinstance(max_execution_seconds, bool) or not isinstance(max_execution_seconds, (int, float)):
            raise TypeError("max_execution_seconds must be numeric.")
        if not 0.01 <= max_execution_seconds <= 60:
            raise ValueError("max_execution_seconds must be between 0.01 and 60.")

    except FileNotFoundError:
        return {"success": False, "error": "Folder does not exist."}

    except PermissionError:
        return {"success": False, "error": "Permission denied."}

    except (TypeError, ValueError) as error:
        return {"success": False, "error": str(error)}

    except OSError as error:
        return {"success": False, "error": str(error)}

    roots = allowed_roots if allowed_roots is not None else _default_allowed_roots()
    validation = validate_analysis_path(str(folder_path), roots)
    if not validation["success"]:
        return validation
    root = validation["folder"]

    category_counts = defaultdict(int)
    category_sizes = defaultdict(int)

    results = []

    scanned_files = 0
    scanned_directories = 0
    scanned_items = 0
    candidate_files_found = 0
    empty_files = 0
    junk_directory_count = 0
    skipped_items = 0
    total_candidate_size = 0
    limit_reasons = set()
    deadline = start_time + max_execution_seconds
    pending_directories = [(root, 0)]

    try:
        while pending_directories:
            if scanned_items >= max_items or time.perf_counter() >= deadline:
                limit_reasons.add(
                    "max_items" if scanned_items >= max_items else "execution_time"
                )
                break

            current_path, depth = pending_directories.pop()
            try:
                with os.scandir(current_path) as entries:
                    for entry in entries:
                        if scanned_items >= max_items or time.perf_counter() >= deadline:
                            limit_reasons.add(
                                "max_items" if scanned_items >= max_items else "execution_time"
                            )
                            break
                        scanned_items += 1
                        item_path = Path(entry.path)
                        if is_reparse_point(item_path):
                            skipped_items += 1
                            continue

                        try:
                            item_stat = entry.stat(follow_symlinks=False)
                        except (PermissionError, FileNotFoundError, OSError):
                            skipped_items += 1
                            continue

                        if stat.S_ISDIR(item_stat.st_mode):
                            scanned_directories += 1
                            if entry.name.lower() in JUNK_DIRECTORY_NAMES:
                                junk_directory_count += 1
                            if depth < max_depth:
                                pending_directories.append((item_path, depth + 1))
                            else:
                                limit_reasons.add("max_depth")
                            continue

                        if not stat.S_ISREG(item_stat.st_mode):
                            skipped_items += 1
                            continue

                        scanned_files += 1
                        extension = item_path.suffix.lower()
                        size_bytes = item_stat.st_size
                        categories = []
                        if extension in JUNK_EXTENSIONS:
                            categories.append(JUNK_EXTENSIONS[extension])
                        if size_bytes == 0:
                            categories.append("empty")
                            empty_files += 1
                        if not categories:
                            continue

                        candidate_files_found += 1
                        total_candidate_size += size_bytes
                        for category in categories:
                            category_counts[category] += 1
                            category_sizes[category] += size_bytes
                        if len(results) < result_limit:
                            results.append({
                                "name": entry.name,
                                "path": str(item_path),
                                "extension": extension,
                                "size_bytes": size_bytes,
                                "size_mb": bytes_to_mb(size_bytes),
                                "categories": categories,
                                "modified_time": item_stat.st_mtime
                            })
            except (PermissionError, FileNotFoundError, OSError):
                skipped_items += 1

            if limit_reasons:
                break

    except OSError as error:
        return {
            "success": False,
            "error": f"Scanning error: {error}"
        }

    execution_time = round(
        time.perf_counter() - start_time, 3
    )
    limit_reached = bool(limit_reasons)
    scan_status = "limited" if limit_reached else "completed"

    return {
        "success": True,
        "folder_path": str(root),
        "scanned_files": scanned_files,
        "scanned_directories": scanned_directories,
        "scanned_items": scanned_items,
        "max_items": max_items,
        "max_depth": max_depth,
        "limit_reached": limit_reached,
        "limit_reasons": sorted(limit_reasons),
        "max_execution_seconds": max_execution_seconds,
        "candidate_files_found": candidate_files_found,
        "empty_files": empty_files,
        "junk_directory_count": junk_directory_count,
        "category_counts": dict(category_counts),
        "category_sizes_mb": {
            category: bytes_to_mb(size)
            for category, size in category_sizes.items()
        },
        "candidate_size_bytes": total_candidate_size,
        "candidate_size_mb": bytes_to_mb(total_candidate_size),
        "results": results,
        "results_limit": result_limit,
        "results_returned": len(results),
        "results_truncated": candidate_files_found > result_limit,
        "skipped_items": skipped_items,
        "execution_time_seconds": execution_time,
        "scan_status": scan_status,
        "message": (
            "Junk and temporary file detection stopped at a configured scan limit."
            if limit_reached
            else "Junk and temporary file detection completed."
        ),
        "action_taken": "No files or folders were modified or deleted."
    }


if __name__ == "__main__":

    print("\n========== INTELLIOS JUNK DETECTION ==========\n")

    project_path = Path(__file__).resolve().parents[2]

    result = detect_junk_files(
        folder_path=project_path,
        result_limit=200
    )

    if result["success"]:
        for key, value in result.items():
            print(f"{key}: {value}")
    else:
        print("Error:", result["error"])

    print("\n========== DETECTION COMPLETED ==========")
