"""Bounded, read-only filename and folder-name search."""

from __future__ import annotations

import difflib
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from backend.os_modules.filesystem_navigation import get_approved_roots, is_folder_command
from backend.os_modules.folder_metadata_analysis import (
    FILE_CATEGORIES,
    is_reparse_point,
    validate_analysis_path,
)


MAX_SCAN_ENTRIES = 20000
MAX_RESULTS = 100
MAX_DEPTH = 12
MAX_EXECUTION_SECONDS = 5.0
MAX_STORED_MATCHES = 1000
MAX_IMMEDIATE_CHILDREN = 500
MAX_ERROR_DETAILS = 20

_DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".rtf", ".md"}
_SPREADSHEET_EXTENSIONS = {".xls", ".xlsx", ".csv"}
_PRESENTATION_EXTENSIONS = {".ppt", ".pptx"}
_TYPE_EXTENSIONS = {
    **FILE_CATEGORIES,
    "documents": _DOCUMENT_EXTENSIONS,
    "spreadsheets": _SPREADSHEET_EXTENSIONS,
    "presentations": _PRESENTATION_EXTENSIONS,
}
_EXTENSION_ALIASES = {
    extension.lstrip("."): {extension}
    for extension in set().union(*_TYPE_EXTENSIONS.values())
}
_EXTENSION_ALIASES.update({
    "pdfs": {".pdf"},
    "excel": _SPREADSHEET_EXTENSIONS,
    "spreadsheet": _SPREADSHEET_EXTENSIONS,
    "spreadsheets": _SPREADSHEET_EXTENSIONS,
    "powerpoint": _PRESENTATION_EXTENSIONS,
    "presentation": _PRESENTATION_EXTENSIONS,
    "presentations": _PRESENTATION_EXTENSIONS,
    "image": FILE_CATEGORIES["images"],
    "photo": FILE_CATEGORIES["images"],
    "picture": FILE_CATEGORIES["images"],
    "video": FILE_CATEGORIES["videos"],
    "movie": FILE_CATEGORIES["videos"],
    "sound": FILE_CATEGORIES["audio"],
    "archive": FILE_CATEGORIES["archives"],
    "document": _DOCUMENT_EXTENSIONS,
})
_TYPE_ALIASES = {
    "image": "images",
    "images": "images",
    "photo": "images",
    "photos": "images",
    "picture": "images",
    "pictures": "images",
    "video": "videos",
    "videos": "videos",
    "movie": "videos",
    "movies": "videos",
    "audio": "audio",
    "sound": "audio",
    "sounds": "audio",
    "archive": "archives",
    "archives": "archives",
    "document": "documents",
    "documents": "documents",
    "spreadsheet": "spreadsheets",
    "spreadsheets": "spreadsheets",
    "excel": "spreadsheets",
    "presentation": "presentations",
    "presentations": "presentations",
    "powerpoint": "presentations",
    "code": "code",
    "python": "code",
}
_KNOWN_FOLDERS = {
    "desktop": ("Desktop",),
    "document": ("Documents",),
    "documents": ("Documents",),
    "download": ("Downloads",),
    "downloads": ("Downloads",),
    "picture": ("Pictures",),
    "pictures": ("Pictures",),
    "photo": ("Pictures",),
    "photos": ("Pictures",),
    "video": ("Videos",),
    "videos": ("Videos",),
    "music": ("Music",),
}
_PROTECTED_DIRECTORY_NAMES = {
    "$recycle.bin",
    "application data",
    "appdata",
    "config.msi",
    "documents and settings",
    "inetpub",
    "msocache",
    "perfLogs".casefold(),
    "program files",
    "program files (x86)",
    "programdata",
    "recovery",
    "system volume information",
    "windows",
}
_STOP_WORDS = {
    "a", "all", "an", "and", "are", "by", "called", "file", "files",
    "find", "for", "folder", "folders", "from", "get", "in", "inside",
    "is", "it", "latest", "large", "largest", "locate", "match", "matches",
    "me", "more", "my", "name", "named", "newest", "of", "on", "or", "path",
    "pc", "recent", "result", "results", "first",
    "related", "search", "show", "the", "to", "type", "where", "with",
    "within", "downloaded", "laptop", "computer", "project",
}
_CONTENT_SEARCH_PATTERNS = (
    r"\b(?:document|file|pdf|word|excel)\s+contents?\b",
    r"\b(?:inside|within)\s+(?:(?:my|the|this|a)\s+)?(?:document|file|pdf|spreadsheet)\b",
    r"\bsearch\s+(?:for\s+)?(?:text|words?)\s+(?:inside|within)\b",
    r"\b(?:search|find|look\s+for)\b.*\b(?:inside|within)\b.*\b(?:document|file|pdf|spreadsheet)\b",
    r"\b(?:find|search|look\s+for)\b.*\b(?:word|text|phrase|sentence|content)\b.*\b(?:in|inside|within)\b.*\b(?:document|file|pdf|spreadsheet)\b",
    r"\b(?:in|inside|within)\s+(?:the\s+)?contents?\s+of\s+(?:(?:my|the|a)\s+)?(?:document|file|pdf|spreadsheet)\b",
    r"\bread\s+(?:the\s+)?(?:contents?|text)\s+of\b",
)
_WINDOWS_PATH_PATTERN = re.compile(
    r"""(?:"((?:[A-Za-z]:\\|\\\\)[^"]+)"|'((?:[A-Za-z]:\\|\\\\)[^']+)'|([A-Za-z]:\\[^\s,;!?]+))"""
)
_LOCATION_PATTERN = re.compile(
    r"\b(?:in|inside|from|under|on|at)\s+(?:(?:my|the)\s+)?"
    r"(downloads?|documents?|desktop|pictures?|photos?|videos?|music)\b"
    r"(?:\s+(?:folder|directory))?\b",
    re.IGNORECASE,
)


def _normalize_words(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _is_content_search(command: str) -> bool:
    return any(re.search(pattern, command, re.IGNORECASE) for pattern in _CONTENT_SEARCH_PATTERNS)


def _extract_location(command: str) -> tuple[str | None, str | None, str | None]:
    downloaded_match = re.search(r"\bdownloaded\b", command, re.IGNORECASE)
    if downloaded_match:
        stripped = command[:downloaded_match.start()] + command[downloaded_match.end():]
        return "downloads", None, stripped

    location_match = _LOCATION_PATTERN.search(command)
    if location_match:
        folder_key = location_match.group(1).casefold().rstrip("s")
        if folder_key == "download":
            folder_key = "downloads"
        elif folder_key == "document":
            folder_key = "documents"
        elif folder_key == "picture":
            folder_key = "pictures"
        elif folder_key == "photo":
            folder_key = "pictures"
        elif folder_key == "video":
            folder_key = "videos"
        return folder_key, None, command[:location_match.start()] + command[location_match.end():]

    path_match = _WINDOWS_PATH_PATTERN.search(command)
    if path_match:
        path_text = next((value for value in path_match.groups() if value), "")
        if any(part == ".." for part in re.split(r"[\\/]+", path_text)):
            return None, None, None
        stripped = command[:path_match.start()] + command[path_match.end():]
        return None, path_text.rstrip(",;!?"), stripped

    if re.search(r"\b(?:in|inside|within)\s+(?:this|the\s+current)\s+folder\b", command, re.IGNORECASE):
        stripped = re.sub(
            r"\b(?:in|inside|within)\s+(?:this|the\s+current)\s+folder\b",
            " ",
            command,
            flags=re.IGNORECASE,
        )
        return "current_folder", None, stripped
    return None, None, command


def parse_locator_request(command: str) -> dict | None:
    """Parse only explicit name/type-based file and folder location requests."""
    if (
        not isinstance(command, str)
        or not command.strip()
        or is_folder_command(command)
        or _is_content_search(command)
    ):
        return None

    normalized = _normalize_words(command)
    if re.search(r"\b(?:duplicate|duplicates|junk|storage report)\b", normalized):
        return None
    if not re.search(r"\b(find|locate|search|where|show)\b", normalized):
        return None

    location_name, location_path, command_without_location = _extract_location(command)
    if command_without_location is None:
        return None
    parse_text = command_without_location
    normalized_parse = _normalize_words(parse_text)
    tokens = normalized_parse.split()

    extensions: set[str] = set()
    categories: set[str] = set()
    recognized_words: set[str] = set()
    for token in tokens:
        if token in _EXTENSION_ALIASES:
            extensions.update(_EXTENSION_ALIASES[token])
            recognized_words.add(token)
        if token in _TYPE_ALIASES:
            category = _TYPE_ALIASES[token]
            if category in _TYPE_EXTENSIONS:
                categories.add(category)
            recognized_words.add(token)

    folder_only = bool(re.search(r"\b(?:folder|folders|directory|directories)\b", normalized_parse))
    project_request = "project" in tokens and (
        "python" in tokens
        or folder_only
        or bool(re.search(r"\bwhere\b", normalized_parse))
    )
    has_file_language = bool(re.search(r"\b(?:file|files|document|documents)\b", normalized_parse))
    has_explicit_file_context = bool(
        folder_only or project_request or has_file_language or extensions or categories
    )
    if not has_explicit_file_context and not re.search(r"\b(find|locate|search)\b", normalized):
        return None
    if folder_only:
        result_kind = "folders"
    elif project_request:
        result_kind = "both"
        if "python" in tokens:
            extensions.add(".py")
    elif extensions or categories or has_file_language:
        result_kind = "files"
    elif re.search(r"\bwhere\b", normalized_parse) and "project" in tokens:
        result_kind = "both"
    else:
        result_kind = "files"

    sort_by = "relevance"
    if re.search(r"\b(latest|newest|most recent|recently modified)\b", normalized_parse):
        sort_by = "modified"
    elif re.search(r"\b(largest|biggest)\b", normalized_parse):
        sort_by = "size"

    query_tokens = [
        token for token in tokens
        if (
            token not in _STOP_WORDS
            or (token == "project" and not project_request)
        )
        and token not in recognized_words
    ]
    if folder_only:
        query_tokens.extend(token for token in tokens if token in recognized_words)
    if "python" in tokens and project_request:
        query_tokens.append("python")
    query_tokens = list(dict.fromkeys(query_tokens))
    if project_request and not query_tokens:
        query_tokens.append("project")

    if location_name == "current_folder":
        location_name = None

    has_criteria = bool(query_tokens or extensions or categories)
    if not has_criteria:
        return None

    broad_scan = bool(re.search(
        r"\b(?:on my laptop|on my computer|on my pc|all drives|every drive|across all drives|everywhere on my laptop)\b",
        normalized,
    ))

    return {
        "query": " ".join(query_tokens),
        "query_tokens": query_tokens,
        "extensions": sorted(extensions),
        "categories": sorted(categories),
        "result_kind": result_kind,
        "sort_by": sort_by,
        "location_name": location_name,
        "location_path": location_path,
        "current_folder": bool(re.search(
            r"\b(?:in|inside|within)\s+(?:this|the\s+current)\s+folder\b",
            command,
            re.IGNORECASE,
        )),
        "include_all_drives": broad_scan,
        "project_request": project_request,
    }


def _path_key(path: Path) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def _is_drive_root(path: Path) -> bool:
    return bool(path.anchor) and path == Path(path.anchor)


def _default_search_roots(
    allowed_roots: list[Path],
    include_all_drives: bool,
) -> list[Path]:
    project_root = Path(__file__).resolve().parents[2]
    profile_root = Path(os.environ.get("USERPROFILE", str(Path.home())))
    public_root = Path(os.environ["PUBLIC"]) if os.environ.get("PUBLIC") else None
    preferred = [
        _known_folder_path(name)
        for name in ("desktop", "documents", "downloads", "pictures", "videos", "music")
    ]
    preferred.extend((project_root, profile_root))
    if public_root is not None:
        preferred.append(public_root)
    if include_all_drives:
        preferred.extend(allowed_roots)
    else:
        preferred.extend(root for root in allowed_roots if not _is_drive_root(root))

    roots: list[Path] = []
    seen: set[str] = set()
    for candidate in preferred:
        if candidate is None:
            continue
        validation = validate_analysis_path(str(candidate), allowed_roots)
        if not validation.get("success"):
            continue
        candidate = validation["folder"]
        key = _path_key(candidate)
        if key in seen or (not include_all_drives and _is_drive_root(candidate)):
            continue
        seen.add(key)
        roots.append(candidate)
    return roots


def _known_folder_path(name: str) -> Path | None:
    if name == "downloads":
        try:
            from backend.os_modules.filesystem_navigation import _resolve_known_folder

            resolved, error = _resolve_known_folder("downloads")
            return resolved if error is None else None
        except (ImportError, OSError, ValueError):
            return None

    folder_names = _KNOWN_FOLDERS.get(name)
    if not folder_names:
        return None
    registry_value_names = {
        "desktop": "Desktop",
        "document": "Personal",
        "documents": "Personal",
        "picture": "My Pictures",
        "pictures": "My Pictures",
        "photo": "My Pictures",
        "photos": "My Pictures",
        "video": "My Video",
        "videos": "My Video",
        "music": "My Music",
    }
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                configured_path, _ = winreg.QueryValueEx(key, registry_value_names[name])
            expanded_path = Path(os.path.expandvars(configured_path))
            if expanded_path.is_dir():
                return expanded_path
        except (ImportError, OSError, KeyError):
            pass
    return Path.home() / folder_names[0]


def _is_protected_directory(path: Path) -> bool:
    return any(part.casefold() in _PROTECTED_DIRECTORY_NAMES for part in path.parts)


def _is_hidden_or_system(entry: os.DirEntry) -> bool:
    if entry.name.startswith("."):
        return True
    try:
        attributes = entry.stat(follow_symlinks=False).st_file_attributes
    except (AttributeError, OSError, PermissionError):
        return False
    return bool(attributes & 0x6)


def _human_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024
    return f"{size_bytes} B"


def _modified_at(timestamp: float) -> str | None:
    try:
        return datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return None


def _match_score(name: str, query_tokens: list[str], query: str) -> int:
    normalized_name = _normalize_words(os.path.splitext(name)[0])
    if not query_tokens:
        return 50
    if normalized_name == _normalize_words(query):
        return 100
    if all(token in normalized_name.split() for token in query_tokens):
        return 90
    if all(token in normalized_name for token in query_tokens):
        return 80
    if len(query_tokens) == 1 and query_tokens[0] in normalized_name:
        return 55
    ratio = difflib.SequenceMatcher(None, _normalize_words(query), normalized_name).ratio()
    return int(35 + ratio * 25) if ratio >= 0.65 else 0


def _file_category(extension: str) -> str:
    if extension in _SPREADSHEET_EXTENSIONS:
        return "spreadsheets"
    if extension in _PRESENTATION_EXTENSIONS:
        return "presentations"
    if extension in _DOCUMENT_EXTENSIONS:
        return "documents"
    for category, extensions in FILE_CATEGORIES.items():
        if extension in extensions:
            return category
    return "other"


def _format_file(path: Path, file_stat: os.stat_result, score: int) -> dict:
    extension = path.suffix.casefold()
    return {
        "kind": "file",
        "name": path.name,
        "extension": extension,
        "category": _file_category(extension),
        "path": str(path),
        "size_bytes": file_stat.st_size,
        "size": _human_size(file_stat.st_size),
        "modified_at": _modified_at(file_stat.st_mtime),
        "parent_folder": str(path.parent),
        "exists": True,
        "accessible": True,
        "relevance": score,
        "_modified_timestamp": file_stat.st_mtime,
    }


def _count_immediate_children(
    folder: Path,
    deadline: float,
    budget: dict,
) -> dict:
    counts = {"files": 0, "folders": 0}
    scanned = 0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if time.monotonic() >= deadline or scanned >= MAX_IMMEDIATE_CHILDREN:
                    if time.monotonic() >= deadline:
                        budget["stop_reason"] = "execution_time"
                    return {
                        "counts": counts,
                        "complete": False,
                        "scanned": scanned,
                    }
                if budget["scanned"] >= budget["max_entries"]:
                    budget["stop_reason"] = "scan_budget"
                    return {"counts": counts, "complete": False, "scanned": scanned}
                budget["scanned"] += 1
                scanned += 1
                try:
                    if is_reparse_point(Path(entry.path)):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        counts["folders"] += 1
                    elif entry.is_file(follow_symlinks=False):
                        counts["files"] += 1
                except (OSError, PermissionError):
                    continue
    except (OSError, PermissionError):
        return {"counts": None, "complete": False, "scanned": scanned}
    return {"counts": counts, "complete": True, "scanned": scanned}


def _format_folder(
    path: Path,
    folder_stat: os.stat_result,
    score: int,
    deadline: float,
    budget: dict,
) -> dict:
    child_counts = _count_immediate_children(path, deadline, budget)
    return {
        "kind": "folder",
        "name": path.name,
        "extension": "",
        "category": "folder",
        "path": str(path),
        "modified_at": _modified_at(folder_stat.st_mtime),
        "parent_folder": str(path.parent),
        "exists": True,
        "accessible": child_counts["counts"] is not None,
        "immediate_child_counts": child_counts["counts"],
        "child_counts_complete": child_counts["complete"],
        "relevance": score,
        "_modified_timestamp": folder_stat.st_mtime,
    }


def _matches_metadata(
    name: str,
    extension: str,
    is_directory: bool,
    request: dict,
    containing_folder: Path,
) -> int:
    if request["result_kind"] == "files" and is_directory:
        return 0
    if request["result_kind"] == "folders" and not is_directory:
        return 0
    if not is_directory:
        if request["extensions"] and extension not in request["extensions"]:
            return 0
        if request["categories"] and not any(
            extension in _TYPE_EXTENSIONS.get(category, set())
            for category in request["categories"]
        ):
            return 0
        if request["sort_by"] == "size" and request["query"] == "":
            pass
    score = _match_score(name, request["query_tokens"], request["query"])
    if (
        score == 0
        and not is_directory
        and request["project_request"]
        and extension == ".py"
    ):
        for parent in (containing_folder, *containing_folder.parents):
            score = max(
                score,
                _match_score(parent.name, request["query_tokens"], request["query"]),
            )
    return score


def _sort_results(results: list[dict], sort_by: str) -> None:
    if sort_by == "modified":
        results.sort(key=lambda item: (item["_modified_timestamp"], item["relevance"]), reverse=True)
    elif sort_by == "size":
        results.sort(
            key=lambda item: (item.get("size_bytes", -1), item["relevance"]),
            reverse=True,
        )
    else:
        results.sort(
            key=lambda item: (item["relevance"], item["_modified_timestamp"]),
            reverse=True,
        )


def locate_files(
    command: str,
    current_path: str | None = None,
    *,
    allowed_roots: list[Path] | None = None,
    search_roots: list[Path] | None = None,
    max_scan_entries: int = MAX_SCAN_ENTRIES,
    max_seconds: float = MAX_EXECUTION_SECONDS,
    max_depth: int = MAX_DEPTH,
    result_limit: int = MAX_RESULTS,
) -> dict:
    """Search approved directories by filename and folder name only."""
    if isinstance(command, str):
        path_match = _WINDOWS_PATH_PATTERN.search(command)
        if path_match:
            path_text = next((value for value in path_match.groups() if value), "")
            if any(part == ".." for part in re.split(r"[\\/]+", path_text)):
                return {
                    "success": False,
                    "error": "Parent-directory traversal is not allowed.",
                    "error_code": "path_traversal",
                }
    request = parse_locator_request(command)
    if request is None:
        return {
            "success": False,
            "error": "Specify a file or folder name, type, or extension. Document-content search is not supported.",
            "error_code": "invalid_locator_query",
        }
    if isinstance(max_scan_entries, bool) or not isinstance(max_scan_entries, int) or not 1 <= max_scan_entries <= 100000:
        return {"success": False, "error": "max_scan_entries must be between 1 and 100000."}
    if isinstance(max_seconds, bool) or not isinstance(max_seconds, (int, float)) or not 0.01 <= max_seconds <= 60:
        return {"success": False, "error": "max_seconds must be between 0.01 and 60."}
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or not 1 <= max_depth <= 30:
        return {"success": False, "error": "max_depth must be between 1 and 30."}
    if isinstance(result_limit, bool) or not isinstance(result_limit, int) or not 1 <= result_limit <= MAX_RESULTS:
        return {"success": False, "error": f"result_limit must be between 1 and {MAX_RESULTS}."}

    validation_roots = allowed_roots if allowed_roots is not None else get_approved_roots()
    if not isinstance(validation_roots, list) or not validation_roots:
        return {"success": False, "error": "No approved search roots are available.", "error_code": "no_approved_roots"}

    search_root_path = None
    if request["location_path"]:
        raw_path = request["location_path"]
        if any(part == ".." for part in re.split(r"[\\/]+", raw_path)):
            return {"success": False, "error": "Parent-directory traversal is not allowed.", "error_code": "path_traversal"}
        scope_validation = validate_analysis_path(raw_path, validation_roots)
        if not scope_validation["success"]:
            return {
                "success": False,
                "panel_type": "file_locator",
                "error": f"The requested folder cannot be searched: {scope_validation.get('error', 'It is unavailable or outside approved locations.')}",
                "error_code": scope_validation.get("error_code", "invalid_root"),
                "search_root_path": raw_path,
            }
        search_root_path = str(scope_validation["folder"])
        roots_to_scan = [scope_validation["folder"]]
    elif request["location_name"]:
        if request["location_name"] == "current_folder":
            if not isinstance(current_path, str) or not current_path.strip():
                return {"success": False, "error": "No selected folder is available for this search.", "error_code": "path_required"}
            requested_root = current_path
        else:
            known_folder = _known_folder_path(request["location_name"])
            if known_folder is None:
                return {
                    "success": False,
                    "panel_type": "file_locator",
                    "error": f"The requested {request['location_name']} folder could not be resolved.",
                    "error_code": "known_folder_unavailable",
                }
            requested_root = str(known_folder)
        scope_validation = validate_analysis_path(str(requested_root), validation_roots)
        if not scope_validation["success"]:
            return {
                "success": False,
                "panel_type": "file_locator",
                "error": f"The requested {request['location_name']} folder cannot be searched: {scope_validation.get('error', 'It is unavailable or outside approved locations.')}",
                "error_code": scope_validation.get("error_code", "invalid_root"),
                "search_root_path": str(requested_root),
            }
        search_root_path = str(scope_validation["folder"])
        roots_to_scan = [scope_validation["folder"]]
    elif request["current_folder"]:
        if not isinstance(current_path, str) or not current_path.strip():
            return {"success": False, "error": "No selected folder is available for this search.", "error_code": "path_required"}
        scope_validation = validate_analysis_path(current_path, validation_roots)
        if not scope_validation["success"]:
            return {
                "success": False,
                "panel_type": "file_locator",
                "error": f"The selected folder cannot be searched: {scope_validation.get('error', 'It is unavailable or outside approved locations.')}",
                "error_code": scope_validation.get("error_code", "invalid_root"),
                "search_root_path": current_path,
            }
        search_root_path = str(scope_validation["folder"])
        roots_to_scan = [scope_validation["folder"]]
    elif search_roots is not None:
        roots_to_scan = [Path(root) for root in search_roots]
    else:
        roots_to_scan = _default_search_roots(validation_roots, request["include_all_drives"])

    if not roots_to_scan:
        return {"success": False, "error": "No eligible search roots are available.", "error_code": "no_search_roots"}
    if search_root_path and _is_protected_directory(Path(search_root_path)):
        return {
            "success": False,
            "panel_type": "file_locator",
            "error": "The requested folder is protected and cannot be searched.",
            "error_code": "protected_root",
            "search_root_path": search_root_path,
        }

    started_at = time.monotonic()
    deadline = started_at + float(max_seconds)
    budget = {"scanned": 0, "max_entries": max_scan_entries, "stop_reason": None}
    found: list[dict] = []
    seen_paths: set[str] = set()
    errors: list[dict] = []
    skipped_reparse_points = 0
    skipped_protected_directories = 0
    skipped_hidden_or_system_entries = 0
    inaccessible_entries = 0
    depth_limited = False
    total_matches = 0
    visited_directories: set[str] = set()
    directories_visited = 0
    roots_scanned: list[str] = []
    stop_reason = None

    for requested_root in roots_to_scan:
        if time.monotonic() >= deadline:
            stop_reason = "execution_time"
            break
        validation = validate_analysis_path(str(requested_root), validation_roots)
        if not validation["success"]:
            errors.append({
                "path": str(requested_root),
                "error_code": validation.get("error_code", "invalid_root"),
                "error": validation.get("error", "Search root is not accessible."),
            })
            inaccessible_entries += 1
            continue

        root = validation["folder"]
        if _is_protected_directory(root):
            errors.append({
                "path": str(root),
                "error_code": "protected_root",
                "error": "System and protected directories are excluded from locator searches.",
            })
            inaccessible_entries += 1
            continue
        roots_scanned.append(str(root))
        pending = [(root, 0)]

        while pending:
            if time.monotonic() >= deadline:
                stop_reason = "execution_time"
                break
            if budget["scanned"] >= max_scan_entries:
                stop_reason = "scan_budget"
                break

            current, depth = pending.pop()
            current_key = os.path.normcase(os.fspath(current))
            if current_key in visited_directories:
                continue
            visited_directories.add(current_key)
            directories_visited += 1
            if is_reparse_point(current):
                skipped_reparse_points += 1
                continue

            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if time.monotonic() >= deadline:
                            stop_reason = "execution_time"
                            break
                        if budget["scanned"] >= max_scan_entries:
                            stop_reason = "scan_budget"
                            break
                        budget["scanned"] += 1
                        entry_path_text = entry.path
                        key = os.path.normcase(entry_path_text)
                        if key in seen_paths:
                            continue
                        seen_paths.add(key)

                        try:
                            is_directory = entry.is_dir(follow_symlinks=False)
                            extension = (
                                ""
                                if is_directory
                                else os.path.splitext(entry.name)[1].casefold()
                            )
                            score = _matches_metadata(
                                entry.name,
                                extension,
                                is_directory,
                                request,
                                current,
                            )
                            if not is_directory and score == 0:
                                continue
                            entry_path = Path(entry_path_text)
                            if _is_hidden_or_system(entry):
                                skipped_hidden_or_system_entries += 1
                                continue
                            if is_reparse_point(entry_path):
                                skipped_reparse_points += 1
                                continue
                            entry_stat = entry.stat(follow_symlinks=False)
                        except (OSError, PermissionError) as error:
                            inaccessible_entries += 1
                            if len(errors) < MAX_ERROR_DETAILS:
                                errors.append({
                                    "path": str(entry_path),
                                    "error_code": "permission_denied" if isinstance(error, PermissionError) else "access_error",
                                    "error": str(error),
                                })
                            continue

                        if _is_protected_directory(entry_path) and is_directory:
                            skipped_protected_directories += 1
                            continue

                        if score:
                            total_matches += 1
                            if is_directory:
                                result = _format_folder(entry_path, entry_stat, score, deadline, budget)
                            else:
                                result = _format_file(entry_path, entry_stat, score)
                            found.append(result)
                            if len(found) > MAX_STORED_MATCHES:
                                _sort_results(found, request["sort_by"])
                                found = found[:MAX_STORED_MATCHES]

                        if is_directory and not _is_protected_directory(entry_path):
                            if depth < max_depth:
                                pending.append((entry_path, depth + 1))
                            else:
                                depth_limited = True

                        if budget["stop_reason"]:
                            stop_reason = budget["stop_reason"]
                            break
            except PermissionError as error:
                inaccessible_entries += 1
                if len(errors) < MAX_ERROR_DETAILS:
                    errors.append({"path": str(current), "error_code": "permission_denied", "error": str(error)})
            except OSError as error:
                inaccessible_entries += 1
                if len(errors) < MAX_ERROR_DETAILS:
                    errors.append({"path": str(current), "error_code": "access_error", "error": str(error)})

            if stop_reason:
                break
        if stop_reason:
            break

    _sort_results(found, request["sort_by"])
    result_count = min(result_limit, len(found))
    results = found[:result_count]
    for result in results:
        result.pop("_modified_timestamp", None)
    total_exact = (
        stop_reason is None
        and inaccessible_entries == 0
        and skipped_reparse_points == 0
        and not depth_limited
    )
    total_count = total_matches if total_exact else None
    truncated = total_matches > result_limit or total_matches > MAX_STORED_MATCHES or not total_exact
    elapsed = time.monotonic() - started_at
    partial = not total_exact
    return {
        "success": True,
        "panel_type": "file_locator",
        "query": request["query"],
        "result_kind": request["result_kind"],
        "sort_by": request["sort_by"],
        "results": results,
        "result_count": len(results),
        "total_match_count": total_count,
        "total_match_count_lower_bound": total_matches if not total_exact else None,
        "total_count_exact": total_exact,
        "truncated": truncated,
        "partial": partial,
        "complete": not partial,
        "stop_reason": stop_reason,
        "depth_limit_reached": depth_limited,
        "files_and_directories_scanned": budget["scanned"],
        "directories_visited": directories_visited,
        "scan_limit": max_scan_entries,
        "depth_limit": max_depth,
        "time_limit_seconds": max_seconds,
        "elapsed_seconds": round(elapsed, 3),
        "search_root_path": search_root_path,
        "roots_scanned": roots_scanned,
        "errors": errors[:MAX_ERROR_DETAILS],
        "inaccessible_entries": inaccessible_entries,
        "skipped_reparse_points": skipped_reparse_points,
        "skipped_protected_directories": skipped_protected_directories,
        "skipped_hidden_or_system_entries": skipped_hidden_or_system_entries,
        "read_only": True,
        "action_taken": "Filename, folder-name, and filesystem metadata search only. No file contents were read or changed.",
    }
