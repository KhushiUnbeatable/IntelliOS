
"""
IntelliOS - File and Folder Size Analysis

Purpose:
    Calculate total size of files inside a directory.

Safety:
    Read-only scanning.
    Does not modify, move, or delete files.
    Does not follow symbolic links.
"""

import os
import stat
import time
from pathlib import Path


def bytes_to_mb(size_bytes):
    return round(size_bytes / (1024 * 1024), 2)


def bytes_to_gb(size_bytes):
    return round(size_bytes / (1024 * 1024 * 1024), 3)


def analyze_folder_size(folder_path):
    """
    Recursively calculate folder size and file statistics.

    Args:
        folder_path: Path of the directory to analyze.

    Returns:
        Dictionary containing folder size analysis.
    """

    start_time = time.perf_counter()

    try:
        if not isinstance(folder_path, (str, os.PathLike)):
            raise TypeError("Folder path must be a string or PathLike.")

        if not str(folder_path).strip():
            raise ValueError("Folder path cannot be empty.")

        folder = Path(folder_path).expanduser().resolve(strict=True)

        folder_stat = folder.stat()

        if not stat.S_ISDIR(folder_stat.st_mode):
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

    total_size_bytes = 0
    total_files = 0
    total_directories = 0
    skipped_items = 0
    largest_file = None
    largest_file_size = 0

    def handle_walk_error(error):
        nonlocal skipped_items
        skipped_items += 1

    try:
        for current_root, directories, files in os.walk(
            folder,
            topdown=True,
            onerror=handle_walk_error,
            followlinks=False
        ):

            current_path = Path(current_root)

            # Do not enter directory symbolic links.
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

            # Restrict traversal to non-symlink directories.
            directories[:] = safe_directories

            total_directories += len(safe_directories)

            for file_name in files:
                file_path = current_path / file_name

                try:
                    if file_path.is_symlink():
                        skipped_items += 1
                        continue

                    file_stat = file_path.stat(follow_symlinks=False)

                    if not stat.S_ISREG(file_stat.st_mode):
                        skipped_items += 1
                        continue

                    file_size = file_stat.st_size

                    total_size_bytes += file_size
                    total_files += 1

                    if file_size > largest_file_size:
                        largest_file_size = file_size

                        largest_file = {
                            "name": file_path.name,
                            "path": str(file_path),
                            "size_bytes": file_size,
                            "size_mb": bytes_to_mb(file_size)
                        }

                except (PermissionError, FileNotFoundError, OSError):
                    skipped_items += 1

    except OSError as error:
        return {
            "success": False,
            "error": f"Scanning error: {error}"
        }

    execution_time = round(time.perf_counter() - start_time, 3)

    return {
        "success": True,
        "folder_path": str(folder),
        "total_files": total_files,
        "total_subdirectories": total_directories,
        "total_size_bytes": total_size_bytes,
        "total_size_mb": bytes_to_mb(total_size_bytes),
        "total_size_gb": bytes_to_gb(total_size_bytes),
        "largest_file": largest_file,
        "largest_file_size_bytes": largest_file_size,
        "skipped_items": skipped_items,
        "execution_time_seconds": execution_time,
        "message": "Folder size analysis completed successfully."
    }


if __name__ == "__main__":

    print("\n========== INTELLIOS FOLDER SIZE ANALYSIS ==========\n")

    # Analyze the IntelliOS project directory.
    project_path = Path(__file__).resolve().parents[2]

    result = analyze_folder_size(project_path)

    if result["success"]:

        for key, value in result.items():
            print(f"{key}: {value}")

    else:
        print("Error:", result["error"])

    print("\n========== ANALYSIS COMPLETED ==========")
