
"""
IntelliOS - Duplicate File Detection Module

Features:
    1. Detect duplicate files using SHA-256.
    2. Group files by identical content.
    3. Calculate potential duplicate storage.
    4. Handle inaccessible files safely.

Safety:
    Read-only detection.
    Never deletes or modifies files.
"""

import os
import stat
import hashlib
import time
from pathlib import Path
from collections import defaultdict

from backend.os_modules.folder_metadata_analysis import (
    is_reparse_point,
    validate_analysis_path,
)


def calculate_sha256(file_path, chunk_size=1024 * 1024):
    """
    Calculate SHA-256 hash using chunk-based reading.

    Reads 1 MB at a time to avoid loading
    the entire file into memory.
    """

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:
            chunk = file.read(chunk_size)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def calculate_sha256_bounded(
    file_path,
    chunk_size,
    start_time,
    max_execution_seconds,
    remaining_bytes,
):
    sha256 = hashlib.sha256()
    bytes_read = 0
    stop_reason = None

    with open(file_path, "rb") as file:
        while True:
            if time.perf_counter() - start_time >= max_execution_seconds:
                stop_reason = "execution_time"
                break
            if bytes_read >= remaining_bytes:
                stop_reason = "total_bytes"
                break

            chunk = file.read(min(chunk_size, remaining_bytes - bytes_read))
            if not chunk:
                break
            sha256.update(chunk)
            bytes_read += len(chunk)

    if stop_reason:
        return None, bytes_read, stop_reason
    return sha256.hexdigest(), bytes_read, None


def _is_reparse_point(path):
    return is_reparse_point(path)


def _default_allowed_roots():
    project_root = Path(__file__).resolve().parents[2]
    roots = [project_root]
    user_profile = os.environ.get("USERPROFILE")
    if user_profile:
        roots.append(Path(user_profile))
    return roots


def _validate_allowed_root(folder_path, allowed_roots):
    if not isinstance(folder_path, (str, os.PathLike)):
        return False, "Folder path must be a string or PathLike."
    if not str(folder_path).strip():
        return False, "Folder path cannot be empty."

    roots = allowed_roots if allowed_roots is not None else _default_allowed_roots()
    validation = validate_analysis_path(str(folder_path), roots)
    if not validation["success"]:
        return False, validation.get("error", "Folder validation failed.")
    return True, str(validation["folder"])


def detect_duplicate_files(
    folder_path,
    max_files=10000,
    allowed_roots=None,
    max_total_bytes=1024 * 1024 * 1024,
    max_execution_seconds=30.0,
):
    """
    Detect duplicate files inside a selected directory.

    Args:
        folder_path: Directory to scan.

    Returns:
        Dictionary containing duplicate file groups.
    """

    start_time = time.perf_counter()

    try:
        if isinstance(max_files, bool) or not isinstance(max_files, int):
            raise TypeError("max_files must be an integer.")
        if max_files < 1 or max_files > 100000:
            raise ValueError("max_files must be between 1 and 100000.")
        if isinstance(max_total_bytes, bool) or not isinstance(max_total_bytes, int):
            raise TypeError("max_total_bytes must be an integer.")
        if max_total_bytes < 1 or max_total_bytes > 1024 * 1024 * 1024 * 1024:
            raise ValueError("max_total_bytes must be between 1 and 1099511627776.")
        if isinstance(max_execution_seconds, bool) or not isinstance(max_execution_seconds, (int, float)):
            raise TypeError("max_execution_seconds must be numeric.")
        if max_execution_seconds < 0.001 or max_execution_seconds > 3600:
            raise ValueError("max_execution_seconds must be between 0.001 and 3600.")

        root_valid, root_or_error = _validate_allowed_root(folder_path, allowed_roots)
        if not root_valid:
            raise ValueError(root_or_error)
        root = Path(root_or_error)

    except FileNotFoundError:
        return {
            "success": False,
            "error": "Folder does not exist."
        }

    except PermissionError:
        return {
            "success": False,
            "error": "Permission denied while accessing folder."
        }

    except (TypeError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }

    except OSError as error:
        return {
            "success": False,
            "error": f"Folder access error: {error}"
        }

    # First grouping: files with identical sizes.
    size_groups = defaultdict(list)

    scanned_files = 0
    limit_reached = False
    skipped_items = 0
    bytes_considered = 0
    bytes_hashed = 0
    stopped_reasons = set()

    def handle_walk_error(error):
        nonlocal skipped_items
        skipped_items += 1

    try:
        for current_root, directories, filenames in os.walk(
            root,
            topdown=True,
            onerror=handle_walk_error,
            followlinks=False
        ):

            current_path = Path(current_root)

            safe_directories = []

            for directory_name in directories:
                directory_path = current_path / directory_name

                try:
                    if _is_reparse_point(directory_path):
                        skipped_items += 1
                        continue

                    safe_directories.append(directory_name)

                except OSError:
                    skipped_items += 1

            directories[:] = safe_directories

            for filename in filenames:
                if scanned_files >= max_files:
                    limit_reached = True
                    stopped_reasons.add("file_count")
                    break
                if time.perf_counter() - start_time >= max_execution_seconds:
                    stopped_reasons.add("execution_time")
                    break

                file_path = current_path / filename

                try:
                    if _is_reparse_point(file_path):
                        skipped_items += 1
                        continue

                    file_stat = file_path.stat(follow_symlinks=False)

                    if not stat.S_ISREG(file_stat.st_mode):
                        skipped_items += 1
                        continue

                    if bytes_considered + file_stat.st_size > max_total_bytes:
                        stopped_reasons.add("total_bytes")
                        break

                    scanned_files += 1
                    bytes_considered += file_stat.st_size

                    # Only files of same size can be identical.
                    size_groups[file_stat.st_size].append({
                        "path": str(file_path),
                        "name": filename,
                        "size_bytes": file_stat.st_size
                    })

                except (PermissionError, FileNotFoundError, OSError):
                    skipped_items += 1

            if limit_reached:
                break
            if stopped_reasons:
                break

    except OSError as error:
        return {
            "success": False,
            "error": f"Directory scanning error: {error}"
        }

    duplicate_groups = []
    hashed_files = 0
    stopped_before_hashing = bool(stopped_reasons)

    # Second grouping: calculate SHA-256 only
    # for files sharing the same size.
    for file_size, files in size_groups.items():

        if len(files) < 2:
            continue
        if stopped_before_hashing:
            break
        if time.perf_counter() - start_time >= max_execution_seconds:
            stopped_reasons.add("execution_time")
            break

        hash_groups = defaultdict(list)

        for file_info in files:
            if time.perf_counter() - start_time >= max_execution_seconds:
                stopped_reasons.add("execution_time")
                break
            if bytes_hashed + file_size > max_total_bytes:
                stopped_reasons.add("total_bytes")
                break

            try:
                file_path = Path(file_info["path"])

                if _is_reparse_point(file_path):
                    skipped_items += 1
                    continue

                # Recheck metadata before hashing.
                current_stat = file_path.stat(
                    follow_symlinks=False
                )

                if (
                    not stat.S_ISREG(current_stat.st_mode)
                    or current_stat.st_size != file_size
                ):
                    skipped_items += 1
                    continue

                remaining_bytes = max_total_bytes - bytes_hashed
                file_hash, read_bytes, hash_stop_reason = calculate_sha256_bounded(
                    file_path,
                    1024 * 1024,
                    start_time,
                    max_execution_seconds,
                    remaining_bytes,
                )
                bytes_hashed += read_bytes

                if hash_stop_reason:
                    stopped_reasons.add(hash_stop_reason)
                    break

                # Recheck after hashing to detect basic
                # changes during the read operation.
                final_stat = file_path.stat(
                    follow_symlinks=False
                )

                if (
                    current_stat.st_size != final_stat.st_size
                    or current_stat.st_mtime_ns != final_stat.st_mtime_ns
                    or current_stat.st_ino != final_stat.st_ino
                ):
                    skipped_items += 1
                    continue

                hashed_files += 1
                hash_groups[file_hash].append(file_info)

            except (PermissionError, FileNotFoundError, OSError):
                skipped_items += 1

        for file_hash, matching_files in hash_groups.items():

            if len(matching_files) < 2:
                continue

            duplicate_count = len(matching_files) - 1

            duplicate_groups.append({
                "sha256": file_hash,
                "file_count": len(matching_files),
                "duplicate_count": duplicate_count,
                "file_size_bytes": file_size,
                "potential_duplicate_size_bytes": (
                    duplicate_count * file_size
                ),
                "files": matching_files
            })

    total_duplicate_groups = len(duplicate_groups)

    total_duplicate_files = sum(
        group["duplicate_count"]
        for group in duplicate_groups
    )

    potential_duplicate_size = sum(
        group["potential_duplicate_size_bytes"]
        for group in duplicate_groups
    )

    execution_time = round(
        time.perf_counter() - start_time, 3
    )
    if stopped_reasons:
        scan_status = "stopped"
    elif limit_reached:
        scan_status = "stopped"
    else:
        scan_status = "completed"

    return {
        "success": True,
        "folder_path": str(root),
        "scanned_files": scanned_files,
        "limit_reached": limit_reached,
        "max_files": max_files,
        "max_total_bytes": max_total_bytes,
        "max_execution_seconds": float(max_execution_seconds),
        "bytes_considered": bytes_considered,
        "bytes_hashed": bytes_hashed,
        "stopped_reasons": sorted(stopped_reasons),
        "scan_status": scan_status,
        "completed": scan_status == "completed",
        "hashed_files": hashed_files,
        "duplicate_groups": duplicate_groups,
        "total_duplicate_groups": total_duplicate_groups,
        "total_duplicate_files": total_duplicate_files,
        "potential_duplicate_size_bytes": potential_duplicate_size,
        "potential_duplicate_size_mb": round(
            potential_duplicate_size / (1024 * 1024), 2
        ),
        "skipped_items": skipped_items,
        "execution_time_seconds": execution_time,
        "message": (
            "Duplicate file detection completed successfully."
            if scan_status == "completed"
            else "Duplicate file detection stopped safely because a configured limit was reached."
        ),
        "action_taken": "No files were modified or deleted."
    }


def get_duplicate_files(max_files=5000):
    """Conversational wrapper: bounded duplicate scan in the IntelliOS workspace."""
    project_root = Path(__file__).resolve().parents[2]
    return detect_duplicate_files(
        str(project_root),
        max_files=max_files,
        allowed_roots=[project_root],
        max_total_bytes=1024 * 1024 * 1024,
        max_execution_seconds=30,
    )


if __name__ == "__main__":

    print("\n========== INTELLIOS DUPLICATE DETECTION ==========\n")

    project_path = Path(__file__).resolve().parents[2]

    result = detect_duplicate_files(project_path)

    if result["success"]:

        for key, value in result.items():
            print(f"{key}: {value}")

    else:
        print("Error:", result["error"])

    print("\n========== DETECTION COMPLETED ==========")
