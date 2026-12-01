"""Bounded, read-only directory browsing for explicitly selected folders."""

from __future__ import annotations

import os
import re
import stat
import time
from pathlib import Path

from backend.os_modules.folder_metadata_analysis import (
    is_reparse_point,
    validate_analysis_path,
)


DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
MAX_OFFSET = 10000
MAX_SCAN_ENTRIES = 10101
MAX_COUNT_ENTRIES = 10000
MAX_OPERATION_SECONDS = 5.0

_CURRENT_FOLDER_WORDS = {
    "this folder",
    "this directory",
    "this selected folder",
    "this selected directory",
    "a selected folder",
    "a selected directory",
    "selected folder",
    "selected directory",
    "the selected folder",
    "the selected directory",
    "current folder",
    "current directory",
}


def get_approved_roots() -> list[Path]:
    """Return real user-selectable roots without traversing their contents."""
    roots = [Path(__file__).resolve().parents[2]]
    for environment_name in ("USERPROFILE", "PUBLIC"):
        value = os.environ.get(environment_name)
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

    unique_roots = []
    seen = set()
    for root in roots:
        try:
            normalized = root.expanduser().resolve(strict=True)
        except (FileNotFoundError, PermissionError, OSError):
            continue
        key = os.path.normcase(os.path.normpath(str(normalized)))
        if key not in seen and normalized.is_dir():
            seen.add(key)
            unique_roots.append(normalized)
    return unique_roots


def is_folder_command(command: str) -> bool:
    """Recognize only directory listing/metadata requests, never search requests."""
    if not isinstance(command, str):
        return False
    return bool(_parse_folder_request(command))


def _strip_path_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def _parse_folder_request(command: str) -> dict | None:
    source = " ".join(command.strip().split())
    normalized = source.lower()
    if not source:
        return None

    request_patterns = (
        ("count_files", r"^(?:how many|count)\s+files\s+(?:are\s+)?(?:in|inside)\s+(.+)$"),
        ("count_folders", r"^(?:how many|count)\s+folders\s+(?:are\s+)?(?:in|inside)\s+(.+)$"),
        ("subfolders", r"^(?:show|list)\s+(?:the\s+)?subfolders\s+(?:inside|in)\s+(.+)$"),
        ("largest_files", r"^(?:show|list)\s+(?:my\s+)?largest\s+files\s+(?:in|inside)\s+(.+)$"),
        ("largest_folders", r"^(?:show|list)\s+(?:my\s+)?largest\s+folders\s+(?:in|inside)\s+(.+)$"),
        ("storage_report", r"^(?:give me|show me|generate)\s+(?:a\s+)?storage report\s+(?:for|in)\s+(.+)$"),
        ("browse", r"^(?:show|list)\s+files\s+(?:in|inside)\s+(.+)$"),
        ("browse", r"^(?:open|browse)\s+(?:the\s+)?folder\s+(.+)$"),
        ("browse", r"^open\s+(.+)$"),
    )

    for action, pattern in request_patterns:
        match = re.match(pattern, source, re.IGNORECASE)
        if match:
            path_text = _strip_path_quotes(match.group(1))
            context_reference = re.sub(r"[?!.,]+$", "", path_text.lower()).strip()
            if context_reference in _CURRENT_FOLDER_WORDS:
                return {"action": action, "path": None, "uses_context": True}
            if action == "browse" and path_text.lower() == "my downloads folder":
                return {"action": action, "path": None, "known_folder": "downloads"}
            if action == "browse" and not _looks_like_directory_path(path_text):
                return None
            return {"action": action, "path": path_text}

    if normalized == "open my downloads folder":
        return {"action": "browse", "path": None, "known_folder": "downloads"}

    if normalized in ("show subfolders inside this folder", "show subfolders in this folder"):
        return {"action": "subfolders", "path": None, "uses_context": True}
    if normalized in ("how many files are in this folder", "count files in this folder"):
        return {"action": "count_files", "path": None, "uses_context": True}
    if normalized in ("how many folders are inside this directory", "count folders in this directory"):
        return {"action": "count_folders", "path": None, "uses_context": True}
    if normalized in ("show largest files in this folder", "show largest files in this directory"):
        return {"action": "largest_files", "path": None, "uses_context": True}
    if normalized in ("show largest folders in this folder", "show largest folders in this directory"):
        return {"action": "largest_folders", "path": None, "uses_context": True}
    if normalized in (
        "give me a storage report for this selected directory",
        "give me a storage report for this folder",
        "show me a storage report for this folder",
    ):
        return {"action": "storage_report", "path": None, "uses_context": True}
    return None


def _looks_like_directory_path(value: str) -> bool:
    expanded = os.path.expandvars(os.path.expanduser(value))
    return (
        len(expanded) >= 2 and expanded[1] == ":"
    ) or "\\" in expanded or "/" in expanded or expanded.startswith("\\\\")


def _resolve_known_folder(name: str) -> tuple[Path | None, str | None]:
    if name != "downloads" or os.name != "nt":
        return None, "The Downloads folder could not be resolved on this platform."
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        downloads_id = "{374DE290-123F-4565-9164-39C4925E467B}"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, downloads_id)
        if not isinstance(value, str) or not value.strip():
            return None, "Windows did not return a configured Downloads location."
        return Path(os.path.expandvars(value)).expanduser(), None
    except OSError as error:
        return None, f"Unable to resolve the Windows Downloads location: {error}"


def _format_item(entry: os.DirEntry, folder: Path) -> dict | None:
    item_path = folder / entry.name
    if is_reparse_point(item_path):
        return None

    try:
        item_stat = entry.stat(follow_symlinks=False)
    except (PermissionError, FileNotFoundError, OSError):
        return None

    if stat.S_ISDIR(item_stat.st_mode):
        item_type = "folder"
        extension = None
        size_bytes = None
    elif stat.S_ISREG(item_stat.st_mode):
        item_type = "file"
        extension = item_path.suffix.lower() or None
        size_bytes = item_stat.st_size
    else:
        return None

    return {
        "name": entry.name,
        "path": str(item_path),
        "type": item_type,
        "extension": extension,
        "size_bytes": size_bytes,
        "modified_at": item_stat.st_mtime,
    }


def browse_directory(
    folder_path: str | os.PathLike,
    allowed_roots: list[Path] | None = None,
    offset: int = 0,
    limit: int = DEFAULT_PAGE_SIZE,
    folders_only: bool = False,
) -> dict:
    """Return one bounded page of immediate children; no recursion or file reads."""
    if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= MAX_OFFSET:
        return {"success": False, "error": f"offset must be between 0 and {MAX_OFFSET}."}
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_PAGE_SIZE:
        return {"success": False, "error": f"limit must be between 1 and {MAX_PAGE_SIZE}."}
    if not isinstance(folders_only, bool):
        return {"success": False, "error": "folders_only must be a boolean."}

    roots = allowed_roots if allowed_roots is not None else get_approved_roots()
    validation = validate_analysis_path(str(folder_path), roots)
    if not validation["success"]:
        return validation

    folder = validation["folder"]
    allowed_root = validation["allowed_root"]
    start_time = time.perf_counter()
    page_items = []
    skipped_items = 0
    raw_scanned = 0
    has_more = False
    complete = False
    timed_out = False
    lookahead = False

    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                raw_scanned += 1
                if raw_scanned > MAX_SCAN_ENTRIES:
                    has_more = True
                    break
                if time.perf_counter() - start_time >= MAX_OPERATION_SECONDS:
                    timed_out = True
                    has_more = True
                    break
                if raw_scanned <= offset:
                    continue

                item = _format_item(entry, folder)
                if item is None:
                    skipped_items += 1
                    continue
                if folders_only and item["type"] != "folder":
                    continue
                if len(page_items) >= limit:
                    has_more = True
                    lookahead = True
                    break
                page_items.append(item)
            else:
                complete = True
    except PermissionError as error:
        return {
            "success": False,
            "folder_path": str(folder),
            "error": f"Permission denied while listing folder: {error}",
            "error_code": "permission_denied",
        }
    except FileNotFoundError:
        return {
            "success": False,
            "error": "Folder no longer exists.",
            "error_code": "not_found",
        }
    except OSError as error:
        return {
            "success": False,
            "folder_path": str(folder),
            "error": f"Unable to list folder: {error}",
            "error_code": "access_error",
        }

    breadcrumbs = []
    current = folder
    while True:
        breadcrumbs.append({"name": current.name or str(current), "path": str(current)})
        if current == allowed_root or current.parent == current:
            break
        current = current.parent
    breadcrumbs.reverse()

    folders = [item for item in page_items if item["type"] == "folder"]
    files = [item for item in page_items if item["type"] == "file"]
    candidate_next_offset = (raw_scanned - 1 if lookahead else raw_scanned)
    next_offset = (
        candidate_next_offset
        if has_more and candidate_next_offset <= MAX_OFFSET
        else None
    )
    budget_reached = timed_out or raw_scanned > MAX_SCAN_ENTRIES or (
        has_more and next_offset is None
    )
    return {
        "success": True,
        "folder_path": str(folder),
        "folder_name": folder.name or str(folder),
        "allowed_root": str(allowed_root),
        "parent_path": str(folder.parent) if folder != allowed_root else None,
        "breadcrumbs": breadcrumbs,
        "items": page_items,
        "folders": folders,
        "files": files,
        "folder_count": len(folders),
        "file_count": len(files),
        "offset": offset,
        "next_offset": next_offset,
        "limit": limit,
        "has_more": has_more,
        "complete": complete and not has_more,
        "partial": budget_reached,
        "limit_reached": budget_reached,
        "stop_reason": (
            "execution_time" if timed_out
            else "scan_budget" if raw_scanned > MAX_SCAN_ENTRIES
            else "maximum_offset" if has_more and next_offset is None
            else None
        ),
        "timed_out": timed_out,
        "total_items": len(page_items) if complete and offset == 0 else None,
        "raw_entries_scanned": min(raw_scanned, MAX_SCAN_ENTRIES),
        "skipped_items": skipped_items,
        "folders_only": folders_only,
        "read_only": True,
        "action_taken": "Read-only listing of immediate folder entries. No file contents were read or changed.",
    }


def count_directory_entries(
    folder_path: str | os.PathLike,
    allowed_roots: list[Path] | None = None,
    max_items: int = MAX_COUNT_ENTRIES,
) -> dict:
    if isinstance(max_items, bool) or not isinstance(max_items, int) or not 1 <= max_items <= MAX_COUNT_ENTRIES:
        return {"success": False, "error": f"max_items must be between 1 and {MAX_COUNT_ENTRIES}."}
    roots = allowed_roots if allowed_roots is not None else get_approved_roots()
    validation = validate_analysis_path(str(folder_path), roots)
    if not validation["success"]:
        return validation

    folder = validation["folder"]
    counts = {"files": 0, "folders": 0}
    scanned_items = 0
    skipped_items = 0
    limit_reached = False
    start_time = time.perf_counter()
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if scanned_items >= max_items or time.perf_counter() - start_time >= MAX_OPERATION_SECONDS:
                    limit_reached = True
                    break
                scanned_items += 1
                item = _format_item(entry, folder)
                if item is None:
                    skipped_items += 1
                else:
                    counts["folders" if item["type"] == "folder" else "files"] += 1
    except PermissionError as error:
        return {
            "success": False,
            "folder_path": str(folder),
            "error": f"Permission denied while counting folder entries: {error}",
            "error_code": "permission_denied",
        }
    except OSError as error:
        return {
            "success": False,
            "folder_path": str(folder),
            "error": f"Unable to count folder entries: {error}",
            "error_code": "access_error",
        }

    return {
        "success": True,
        "folder_path": str(folder),
        "counts": counts,
        "scanned_items": scanned_items,
        "max_items": max_items,
        "limit_reached": limit_reached,
        "skipped_items": skipped_items,
        "read_only": True,
        "action_taken": "Read-only direct-child counts. No file contents were read or changed.",
    }


def _extract_context_path(current_path: str | None) -> str | None:
    return current_path.strip() if isinstance(current_path, str) and current_path.strip() else None


def execute_folder_command(
    command: str,
    current_path: str | None = None,
    allowed_roots: list[Path] | None = None,
) -> dict:
    """Execute one explicitly requested, read-only folder operation."""
    request = _parse_folder_request(command)
    if not request:
        return {"success": False, "error": "Please specify a supported folder operation."}

    roots = allowed_roots if allowed_roots is not None else get_approved_roots()
    folder_path = request.get("path")
    if request.get("known_folder") == "downloads":
        resolved, error = _resolve_known_folder("downloads")
        if error:
            return {"success": False, "error": error, "error_code": "known_folder_unavailable"}
        folder_path = str(resolved)
    elif request.get("uses_context"):
        folder_path = _extract_context_path(current_path)

    if not folder_path:
        return {
            "success": False,
            "error": "Which folder should I use? Provide its full path, or open a folder first.",
            "error_code": "path_required",
        }

    folder_path = os.path.expandvars(os.path.expanduser(str(folder_path)))
    action = request["action"]
    if action in ("browse", "subfolders"):
        result = browse_directory(
            folder_path,
            allowed_roots=roots,
            folders_only=action == "subfolders",
        )
        result["panel_type"] = "folder_browser"
        return result

    if action in ("count_files", "count_folders"):
        result = count_directory_entries(folder_path, allowed_roots=roots)
        if result["success"]:
            requested_count = "files" if action == "count_files" else "folders"
            result["requested_count"] = requested_count
            result["requested_count_value"] = result["counts"][requested_count]
            result["panel_type"] = "folder_counts"
        return result

    if action in ("largest_files", "largest_folders"):
        from backend.os_modules.file_ranking_analysis import analyze_file_ranking

        result = analyze_file_ranking(
            folder_path,
            allowed_roots=roots,
            result_limit=20,
            max_items=10000,
        )
        if result["success"]:
            result["panel_type"] = action
        return result

    if action == "storage_report":
        from backend.os_modules.storage_recommendations import generate_storage_report

        result = generate_storage_report(
            folder_path=folder_path,
            result_limit=20,
            max_items=10000,
            max_duplicate_files=1000,
            allowed_roots=roots,
        )
        if result["success"]:
            result["panel_type"] = "storage_report"
        return result

    return {"success": False, "error": "Unsupported folder operation."}
