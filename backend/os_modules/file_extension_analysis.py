
"""
IntelliOS - File Extension Analysis

Features:
    1. Count files by extension.
    2. Calculate total size per extension.
    3. Identify files without extensions.
    4. Rank extensions by file count.
    5. Rank extensions by total storage.

Safety:
    Read-only analysis.
    No file modification or deletion.
"""

import os
import stat
import time
from pathlib import Path


def analyze_file_extensions(folder_path, top_limit=20):
    """
    Analyze file extensions inside a directory recursively.

    Args:
        folder_path: Directory to analyze.
        top_limit: Maximum number of extension categories to return.

    Returns:
        Dictionary containing extension statistics.
    """

    start_time = time.perf_counter()

    try:
        if not isinstance(folder_path, (str, os.PathLike)):
            raise TypeError("Folder path must be a string or PathLike.")

        if not str(folder_path).strip():
            raise ValueError("Folder path cannot be empty.")

        if isinstance(top_limit, bool) or not isinstance(top_limit, int):
            raise TypeError("top_limit must be an integer.")

        if top_limit < 1:
            raise ValueError("top_limit must be greater than zero.")

        root = Path(folder_path).expanduser().resolve(strict=True)

        if not root.is_dir():
            raise ValueError("Provided path is not a directory.")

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

    extension_stats = {}

    total_files = 0
    total_size_bytes = 0
    files_without_extension = 0
    skipped_items = 0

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
                    if directory_path.is_symlink():
                        skipped_items += 1
                        continue

                    safe_directories.append(directory_name)

                except OSError:
                    skipped_items += 1

            directories[:] = safe_directories

            for filename in filenames:

                file_path = current_path / filename

                try:
                    if file_path.is_symlink():
                        skipped_items += 1
                        continue

                    file_stat = file_path.stat(follow_symlinks=False)

                    if not stat.S_ISREG(file_stat.st_mode):
                        skipped_items += 1
                        continue

                    extension = file_path.suffix.lower()

                    if not extension:
                        extension = "[no extension]"
                        files_without_extension += 1

                    if extension not in extension_stats:
                        extension_stats[extension] = {
                            "file_count": 0,
                            "total_size_bytes": 0
                        }

                    extension_stats[extension]["file_count"] += 1
                    extension_stats[extension]["total_size_bytes"] += (
                        file_stat.st_size
                    )

                    total_files += 1
                    total_size_bytes += file_stat.st_size

                except (PermissionError, FileNotFoundError, OSError):
                    skipped_items += 1

    except OSError as error:
        return {
            "success": False,
            "error": f"Analysis error: {error}"
        }

    extension_results = []

    for extension, data in extension_stats.items():

        size_bytes = data["total_size_bytes"]

        extension_results.append({
            "extension": extension,
            "file_count": data["file_count"],
            "total_size_bytes": size_bytes,
            "total_size_mb": round(
                size_bytes / (1024 * 1024), 2
            )
        })

    by_file_count = sorted(
        extension_results,
        key=lambda item: item["file_count"],
        reverse=True
    )

    by_storage = sorted(
        extension_results,
        key=lambda item: item["total_size_bytes"],
        reverse=True
    )

    execution_time = round(time.perf_counter() - start_time, 3)

    return {
        "success": True,
        "folder_path": str(root),
        "total_files": total_files,
        "unique_extensions": len(extension_results),
        "files_without_extension": files_without_extension,
        "total_size_bytes": total_size_bytes,
        "top_extensions_by_count": by_file_count[:top_limit],
        "top_extensions_by_storage": by_storage[:top_limit],
        "skipped_items": skipped_items,
        "execution_time_seconds": execution_time,
        "message": "File extension analysis completed successfully."
    }


if __name__ == "__main__":

    print("\n========== INTELLIOS FILE EXTENSION ANALYSIS ==========\n")

    project_path = Path(__file__).resolve().parents[2]

    result = analyze_file_extensions(
        folder_path=project_path,
        top_limit=20
    )

    if result["success"]:

        for key, value in result.items():
            print(f"{key}: {value}")

    else:
        print("Error:", result["error"])

    print("\n========== ANALYSIS COMPLETED ==========")
