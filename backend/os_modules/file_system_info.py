
"""
IntelliOS - File System Information Module

Purpose:
    Collect basic metadata of files and directories.

Safety:
    Read-only module.
    Does not create, delete, rename, move, or modify files.
"""

import os
import stat
from pathlib import Path
from datetime import datetime


def bytes_to_mb(size_bytes):
    """Convert bytes into megabytes."""
    return round(size_bytes / (1024 * 1024), 2)


def format_timestamp(timestamp):
    """Convert timestamp into readable local date and time."""
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(
        timespec="seconds"
    )


def get_file_system_info(path):
    """
    Collect metadata for a given file or directory.

    Args:
        path: File or directory path.

    Returns:
        Dictionary containing metadata or error information.
    """

    try:
        if not isinstance(path, (str, os.PathLike)):
            raise TypeError("Path must be a string or PathLike object.")

        if not str(path).strip():
            raise ValueError("Path cannot be empty.")

        target = Path(path).expanduser()

        # Resolve relative paths without requiring the target to exist.
        target = target.resolve(strict=False)

        # stat() retrieves metadata and raises errors for inaccessible paths.
        file_stat = target.stat()

        is_file = stat.S_ISREG(file_stat.st_mode)
        is_directory = stat.S_ISDIR(file_stat.st_mode)
        is_symlink = target.is_symlink()

        if is_file:
            item_type = "file"
        elif is_directory:
            item_type = "directory"
        else:
            item_type = "other"

        size_bytes = file_stat.st_size

        # Windows provides st_birthtime for creation time.
        creation_timestamp = getattr(file_stat, "st_birthtime", None)

        information = {
            "success": True,
            "name": target.name if target.name else str(target),
            "path": str(target),
            "parent_directory": str(target.parent),
            "item_type": item_type,
            "is_file": is_file,
            "is_directory": is_directory,
            "is_symlink": is_symlink,
            "extension": target.suffix.lower() if is_file else None,
            "size_bytes": size_bytes,
            "size_mb": bytes_to_mb(size_bytes),
            "creation_time": (
                format_timestamp(creation_timestamp)
                if creation_timestamp is not None
                else None
            ),
            "modified_time": format_timestamp(file_stat.st_mtime),
            "accessed_time": format_timestamp(file_stat.st_atime),
            "permissions": {
                "readable": os.access(target, os.R_OK),
                "writable": os.access(target, os.W_OK),
                "executable": os.access(target, os.X_OK),
            },
            "message": "File system information collected successfully."
        }

        return information

    except FileNotFoundError:
        return {
            "success": False,
            "error": "File or directory does not exist."
        }

    except PermissionError:
        return {
            "success": False,
            "error": "Permission denied. Access is not allowed."
        }

    except (TypeError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }

    except OSError as error:
        return {
            "success": False,
            "error": f"File system error: {error}"
        }


if __name__ == "__main__":

    print("\n========== INTELLIOS FILE SYSTEM INFORMATION ==========\n")

    # Test using the current project directory.
    project_path = Path(__file__).resolve().parents[2]

    result = get_file_system_info(project_path)

    if result["success"]:

        for key, value in result.items():
            print(f"{key}: {value}")

    else:
        print("Error:", result["error"])

    print("\n========== TEST COMPLETED ==========")
