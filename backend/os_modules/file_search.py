
"""
IntelliOS - File Search Module

Features:
    1. Search files by name.
    2. Search files by extension.
    3. Case-insensitive matching.
    4. Recursive directory scanning.

Safety:
    Read-only search.
    Does not read file contents.
    Does not modify or delete files.
    Does not follow symbolic links.
"""

import os
import stat
import time
from pathlib import Path


def search_files(folder_path, query=None, extension=None, limit=100):
    """
    Search files by name or extension inside a directory.

    Args:
        folder_path: Directory to search.
        query: Optional filename keyword.
        extension: Optional file extension, e.g. '.py'.
        limit: Maximum number of matching results.

    Returns:
        Dictionary containing search results.
    """

    start_time = time.perf_counter()

    try:
        if not isinstance(folder_path, (str, os.PathLike)):
            raise TypeError("Folder path must be a string or PathLike.")

        if not str(folder_path).strip():
            raise ValueError("Folder path cannot be empty.")

        if query is not None:
            if not isinstance(query, str):
                raise TypeError("Query must be a string.")

            query = query.strip()

        if extension is not None:
            if not isinstance(extension, str):
                raise TypeError("Extension must be a string.")

            extension = extension.strip().lower()

            if extension and not extension.startswith("."):
                extension = "." + extension

        if not query and not extension:
            raise ValueError("Provide a filename query or extension.")

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("Limit must be an integer.")

        if limit < 1:
            raise ValueError("Limit must be greater than zero.")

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

    results = []
    matched_count = 0
    scanned_count = 0
    skipped_count = 0
    limit_reached = False

    query_lower = query.lower() if query else None

    def handle_walk_error(error):
        nonlocal skipped_count
        skipped_count += 1

    try:
        for current_root, directories, filenames in os.walk(
            root,
            topdown=True,
            onerror=handle_walk_error,
            followlinks=False
        ):

            current_path = Path(current_root)

            # Exclude directory symbolic links.
            safe_directories = []

            for directory_name in directories:
                directory_path = current_path / directory_name

                try:
                    if directory_path.is_symlink():
                        skipped_count += 1
                        continue

                    safe_directories.append(directory_name)

                except OSError:
                    skipped_count += 1

            directories[:] = safe_directories

            for filename in filenames:

                file_path = current_path / filename

                try:
                    if file_path.is_symlink():
                        skipped_count += 1
                        continue

                    file_stat = file_path.stat(follow_symlinks=False)

                    if not stat.S_ISREG(file_stat.st_mode):
                        skipped_count += 1
                        continue

                    scanned_count += 1

                    name_matches = (
                        query_lower is None
                        or query_lower in filename.lower()
                    )

                    extension_matches = (
                        extension is None
                        or file_path.suffix.lower() == extension
                    )

                    if name_matches and extension_matches:

                        matched_count += 1

                        if len(results) < limit:
                            results.append({
                                "name": filename,
                                "path": str(file_path),
                                "extension": file_path.suffix.lower(),
                                "size_bytes": file_stat.st_size,
                                "size_mb": round(
                                    file_stat.st_size / (1024 * 1024), 2
                                )
                            })

                        if len(results) >= limit:
                            limit_reached = True
                            break

                except (PermissionError, FileNotFoundError, OSError):
                    skipped_count += 1

            if limit_reached:
                break

    except OSError as error:
        return {
            "success": False,
            "error": f"Search error: {error}"
        }

    execution_time = round(time.perf_counter() - start_time, 3)

    return {
        "success": True,
        "search_folder": str(root),
        "query": query,
        "extension": extension,
        "scanned_files": scanned_count,
        "matched_files": matched_count,
        "results": results,
        "results_limit": limit,
        "limit_reached": limit_reached,
        "skipped_items": skipped_count,
        "execution_time_seconds": execution_time,
        "message": "File search completed successfully."
    }


if __name__ == "__main__":

    print("\n========== INTELLIOS FILE SEARCH ==========\n")

    project_path = Path(__file__).resolve().parents[2]

    # Test 1: Search files containing 'python'.
    print("TEST 1: Filename Search\n")

    result = search_files(
        folder_path=project_path,
        query="python",
        limit=20
    )

    if result["success"]:
        print("Matched files:", result["matched_files"])

        for file_info in result["results"]:
            print(file_info)
    else:
        print("Error:", result["error"])

    # Test 2: Search Python files.
    print("\nTEST 2: Extension Search\n")

    result = search_files(
        folder_path=project_path,
        extension=".py",
        limit=20
    )

    if result["success"]:
        print("Matched files:", result["matched_files"])

        for file_info in result["results"]:
            print(file_info)
    else:
        print("Error:", result["error"])

    print("\n========== SEARCH TESTS COMPLETED ==========")
