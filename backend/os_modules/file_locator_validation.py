"""Fixture-only validation for the read-only file and folder locator."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import threading
from contextlib import nullcontext
from types import SimpleNamespace
from urllib.request import Request, urlopen
from pathlib import Path
from unittest.mock import patch

from backend.intelligence.command_executor import execute_command
from backend.intelligence.command_router import route_command
from backend.intelligence.conversation_context import conversation_context
from backend.intelligence import unified_voice_pipeline as pipeline_module
from backend.intelligence.safety_manager import check_permission
from backend.intelligence.unified_voice_pipeline import pipeline
from backend.server import IntelliOSRequestHandler, ThreadedHTTPServer
from backend.os_modules.file_locator import (
    _default_search_roots,
    _is_hidden_or_system,
    is_reparse_point,
    locate_files,
    parse_locator_request,
)
from backend.os_modules.folder_metadata_analysis import validate_analysis_path


_TESTS: list[tuple[str, str, str]] = []


def run_test(name: str, condition: bool, details: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    _TESTS.append((name, status, details))
    print(f"{name}: {status}")
    if details:
        print(f"  {details}")


def skip_test(name: str, details: str) -> None:
    _TESTS.append((name, "SKIPPED", details))
    print(f"{name}: SKIPPED")
    print(f"  {details}")


def _snapshot(root: Path) -> dict[str, tuple[int, int, str]]:
    snapshot = {}
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            contents_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            file_stat = path.stat(follow_symlinks=False)
            snapshot[str(path.relative_to(root))] = (
                file_stat.st_size,
                file_stat.st_mtime_ns,
                contents_hash,
            )
    return snapshot


def _search(command: str, root: Path, **options) -> dict:
    return locate_files(
        command,
        allowed_roots=[root],
        search_roots=[root],
        **options,
    )


def _file_results(result: dict) -> list[dict]:
    return [
        item for item in result.get("results", [])
        if item.get("kind") == "file"
    ]


def validate_file_locator() -> dict:
    with tempfile.TemporaryDirectory(
        prefix="intellios_locator_validation_",
        dir=Path.cwd(),
    ) as temporary:
        temp_root = Path(temporary)
        approved_root = temp_root / "approved"
        approved_root.mkdir()

        resume = approved_root / "resume.pdf"
        resume.write_bytes(b"fixture resume metadata test")
        (approved_root / "resume_backup.pdf").write_bytes(b"fixture backup")
        (approved_root / "invoice.pdf").write_bytes(b"fixture invoice one")
        (approved_root / "invoice_copy.pdf").write_bytes(b"fixture invoice two")
        (approved_root / "largest.pdf").write_bytes(b"x" * 2048)
        (approved_root / "quarterly_sales.xlsx").write_bytes(b"fixture spreadsheet")
        (approved_root / "sales.csv").write_bytes(b"fixture csv")
        resume_fixture = approved_root / "resume-fixtures"
        resume_fixture.mkdir()
        for name in (
            "Resume.pdf",
            "My_Resume_2026.PDF",
            "Resume_Final.docx",
            "Project_Resume.pdf",
        ):
            (resume_fixture / name).write_bytes(b"resume-name fixture")

        python_project = approved_root / "Python Project"
        python_project.mkdir()
        (python_project / "main.py").write_bytes(b"fixture code file")
        python_folder = approved_root / "Python"
        python_folder.mkdir()
        (python_folder / "helper.py").write_bytes(b"fixture helper")
        deep_root = approved_root / "depth-test"
        deep_child = deep_root / "one" / "two"
        deep_child.mkdir(parents=True)
        (deep_child / "depth_resume.pdf").write_bytes(b"depth fixture")
        for pdf in approved_root.rglob("*.pdf"):
            os.utime(pdf, (1_700_000_000, 1_700_000_000))
        os.utime(
            approved_root / "resume_backup.pdf",
            (1_700_000_100, 1_700_000_100),
        )

        resume_request = parse_locator_request("Find my resume PDF.")
        run_test(
            "Resume query parsing",
            resume_request is not None
            and resume_request.get("query") == "resume"
            and resume_request.get("extensions") == [".pdf"],
        )
        downloads_request = parse_locator_request(
            "Find my resume PDF in the Downloads folder"
        )
        desktop_request = parse_locator_request("Find my resume PDF on Desktop")
        plural_pdf_request = parse_locator_request("Search for PDFs in Downloads")
        run_test(
            "Known-folder and plural-extension parsing",
            downloads_request is not None
            and downloads_request.get("location_name") == "downloads"
            and desktop_request is not None
            and desktop_request.get("location_name") == "desktop"
            and desktop_request.get("query") == "resume"
            and plural_pdf_request is not None
            and plural_pdf_request.get("location_name") == "downloads"
            and plural_pdf_request.get("extensions") == [".pdf"],
        )
        resume_search = _search(
            f'Find my resume PDF in "{resume_fixture}"',
            resume_fixture,
        )
        resume_names = {item["name"] for item in _file_results(resume_search)}
        run_test(
            "Resume PDF filtering and case-insensitive partial matching",
            resume_names == {
                "Resume.pdf",
                "My_Resume_2026.PDF",
                "Project_Resume.pdf",
            }
            and all(item.get("extension") == ".pdf" for item in _file_results(resume_search))
            and resume_search.get("complete") is True,
        )
        exact_resume = _search(
            f'Find Resume PDF in "{resume_fixture}"',
            resume_fixture,
        )
        run_test(
            "Exact filename match ranks first",
            bool(_file_results(exact_resume))
            and _file_results(exact_resume)[0].get("name") == "Resume.pdf",
        )
        partial_resume = _search(
            f'Find Project Resume PDF in "{resume_fixture}"',
            resume_fixture,
        )
        run_test(
            "Partial filename match filters by requested extension",
            [item["name"] for item in _file_results(partial_resume)] == ["Project_Resume.pdf"],
        )
        missing_resume = _search(
            f'Find missing resume PDF in "{resume_fixture}"',
            resume_fixture,
        )
        run_test(
            "Resume search with no matching name",
            missing_resume.get("result_count") == 0
            and missing_resume.get("complete") is True,
        )

        priority_profile = temp_root / "priority-profile"
        priority_public = temp_root / "priority-public"
        priority_profile.mkdir()
        priority_public.mkdir()
        personal_folders = {
            name: priority_profile / name.title()
            for name in ("desktop", "documents", "downloads", "pictures", "videos", "music")
        }
        for folder in personal_folders.values():
            folder.mkdir()
        with patch.dict(
            os.environ,
            {"USERPROFILE": str(priority_profile), "PUBLIC": str(priority_public)},
        ), patch(
            "backend.os_modules.file_locator._known_folder_path",
            side_effect=lambda name: personal_folders.get(name),
        ):
            priority_roots = _default_search_roots(
                [priority_profile, priority_public],
                include_all_drives=False,
            )
        expected_priority = [
            str(personal_folders[name].resolve())
            for name in ("desktop", "documents", "downloads", "pictures", "videos", "music")
        ]
        run_test(
            "Approved personal folders are searched before broad roots",
            [str(root) for root in priority_roots]
            == expected_priority + [str(priority_profile.resolve()), str(priority_public.resolve())],
        )

        scope_parent = temp_root / "explicit-scope"
        downloads_root = scope_parent / "Downloads"
        documents_root = scope_parent / "Documents"
        desktop_root = scope_parent / "Desktop"
        downloads_root.mkdir(parents=True)
        documents_root.mkdir()
        desktop_root.mkdir()
        (downloads_root / "resume_download.pdf").write_bytes(b"downloads fixture")
        nested_downloads = downloads_root / "nested"
        nested_downloads.mkdir()
        (nested_downloads / "resume_nested.pdf").write_bytes(b"nested downloads fixture")
        (documents_root / "resume_document.pdf").write_bytes(b"documents fixture")
        (desktop_root / "resume_desktop.pdf").write_bytes(b"desktop fixture")
        scanned_scope_directories = []
        real_scandir = os.scandir

        def track_scope_scandir(path):
            scanned_scope_directories.append(Path(path).resolve())
            return real_scandir(path)

        with patch(
            "backend.os_modules.file_locator._known_folder_path",
            side_effect=lambda name: {
                "downloads": downloads_root,
                "documents": documents_root,
                "desktop": desktop_root,
            }.get(name),
        ), patch(
            "backend.os_modules.file_locator.os.scandir",
            side_effect=track_scope_scandir,
        ):
            downloads_only = locate_files(
                "Find my resume PDF in Downloads",
                allowed_roots=[scope_parent],
            )
        expected_downloads_path = str(downloads_root.resolve())
        run_test(
            "Downloads-only search does not traverse unrelated folders",
            downloads_only.get("success") is True
            and downloads_only.get("search_root_path") == expected_downloads_path
            and downloads_only.get("roots_scanned") == [expected_downloads_path]
            and {Path(item["path"]).parent for item in _file_results(downloads_only)}
            == {downloads_root.resolve(), nested_downloads.resolve()}
            and bool(scanned_scope_directories)
            and all(
                path == downloads_root.resolve() or downloads_root.resolve() in path.parents
                for path in scanned_scope_directories
            ),
        )

        large_downloads_root = scope_parent / "LargeDownloads"
        large_downloads_root.mkdir()
        large_resume = None
        for folder_index in range(8):
            folder = large_downloads_root / f"nested_{folder_index:02}"
            folder.mkdir()
            for file_index in range(700):
                (folder / f"noise_{folder_index:02}_{file_index:04}.txt").touch()
            if folder_index == 7:
                large_resume = folder / "Resume.pdf"
                large_resume.touch()

        checked_reparse_paths = []
        hidden_metadata_names = []
        real_reparse_check = is_reparse_point
        real_hidden_check = _is_hidden_or_system

        def track_reparse_check(path):
            checked_reparse_paths.append(Path(path))
            return real_reparse_check(path)

        def track_hidden_check(entry):
            hidden_metadata_names.append(entry.name)
            return real_hidden_check(entry)

        with patch(
            "backend.os_modules.file_locator._known_folder_path",
            return_value=large_downloads_root,
        ), patch(
            "backend.os_modules.file_locator.is_reparse_point",
            side_effect=track_reparse_check,
        ), patch(
            "backend.os_modules.file_locator._is_hidden_or_system",
            side_effect=track_hidden_check,
        ):
            large_downloads_search = locate_files(
                "Find all PDFs in Downloads",
                allowed_roots=[scope_parent],
            )
        run_test(
            "Large Downloads traversal filters extensions before file metadata checks",
            large_downloads_search.get("complete") is True
            and large_downloads_search.get("files_and_directories_scanned", 0) >= 5600
            and large_downloads_search.get("directories_visited") == 9
            and [item.get("path") for item in _file_results(large_downloads_search)]
            == [str(large_resume)]
            and not any(name.endswith(".txt") for name in hidden_metadata_names)
            and not any(path.suffix.casefold() == ".txt" for path in checked_reparse_paths),
        )

        unresolved_scan_attempts = []
        with patch(
            "backend.os_modules.file_locator._known_folder_path",
            return_value=None,
        ), patch(
            "backend.os_modules.file_locator.os.scandir",
            side_effect=lambda path: (
                unresolved_scan_attempts.append(Path(path)),
                real_scandir(path),
            )[1],
        ):
            unresolved_downloads = locate_files(
                "Find my resume PDF in Downloads",
                allowed_roots=[scope_parent],
            )
        run_test(
            "Unresolved specified folder fails without fallback scanning",
            unresolved_downloads.get("success") is False
            and unresolved_downloads.get("error_code") == "known_folder_unavailable"
            and not unresolved_scan_attempts,
        )

        timeout_root = temp_root / "timeout-root"
        timeout_root.mkdir()
        for index in range(1500):
            (timeout_root / f"entry_{index:04}.dat").write_bytes(b"x")

        outside_root = temp_root / "outside"
        outside_root.mkdir()
        (outside_root / "outside_marker.pdf").write_bytes(b"outside fixture")

        exact = _search("Find my resume PDF", approved_root)
        exact_results = exact.get("results", [])
        run_test(
            "Exact filename and metadata",
            exact.get("success") is True
            and bool(exact_results)
            and exact_results[0].get("path") == str(resume)
            and exact_results[0].get("extension") == ".pdf"
            and exact_results[0].get("exists") is True
            and exact_results[0].get("accessible") is True
            and exact_results[0].get("size_bytes") == resume.stat().st_size
            and exact_results[0].get("parent_folder") == str(approved_root),
        )
        run_test(
            "Required file metadata fields",
            bool(exact_results)
            and bool(exact_results[0].get("category"))
            and bool(exact_results[0].get("modified_at"))
            and exact_results[0].get("path") == str(resume),
        )

        partial = _search("Locate files with the name invoice", approved_root)
        run_test(
            "Partial case-insensitive filename search",
            len(_file_results(partial)) == 2
            and all("invoice" in item["name"].casefold() for item in _file_results(partial)),
        )
        approximate = _search("Find resumee PDF", approved_root)
        run_test(
            "Approximate filename matching",
            any(item["name"] == "resume.pdf" for item in _file_results(approximate)),
        )

        pdfs = _search("Find all PDF files", approved_root)
        run_test(
            "PDF extension search",
            pdfs.get("success") is True
            and all(item.get("extension") == ".pdf" for item in _file_results(pdfs))
            and len(_file_results(pdfs)) >= 4,
        )

        excel = _search("Find all Excel files related to sales", approved_root)
        run_test(
            "Excel extension and keyword search",
            excel.get("success") is True
            and {Path(item["path"]).suffix.casefold() for item in _file_results(excel)} == {".xlsx", ".csv"}
            and all(item.get("category") == "spreadsheets" for item in _file_results(excel))
            and all("sales" in item["name"].casefold() for item in _file_results(excel)),
        )

        latest = _search(f'Find my latest PDF in "{approved_root}"', approved_root)
        latest_results = latest.get("results", [])
        run_test(
            "Latest-file sorting",
            latest.get("sort_by") == "modified"
            and bool(latest_results)
            and latest_results[0].get("name") == "resume_backup.pdf",
        )
        largest = _search(f'Find my largest PDF in "{approved_root}"', approved_root)
        largest_results = largest.get("results", [])
        run_test(
            "Largest-file sorting",
            largest.get("sort_by") == "size"
            and bool(largest_results)
            and largest_results[0].get("name") == "largest.pdf",
        )

        folders = _search("Find folders named Python", approved_root)
        python_project_result = next(
            (
                item for item in folders.get("results", [])
                if item.get("path") == str(python_project)
            ),
            {},
        )
        run_test(
            "Folder-name search",
            folders.get("success") is True
            and {item["name"] for item in folders.get("results", []) if item["kind"] == "folder"}
            == {"Python", "Python Project"},
        )
        run_test(
            "Folder immediate-child metadata",
            python_project_result.get("immediate_child_counts") == {"files": 1, "folders": 0}
            and python_project_result.get("child_counts_complete") is True,
        )

        project = _search("Where is my Python project?", approved_root)
        project_names = {Path(item["path"]).name for item in project.get("results", [])}
        run_test(
            "Python project folders and relevant files",
            "Python Project" in project_names
            and "main.py" in project_names
            and all(item.get("kind") in {"file", "folder"} for item in project.get("results", [])),
        )

        missing = _search("Find missing_record PDF", approved_root)
        run_test(
            "Missing-file result",
            missing.get("success") is True
            and missing.get("result_count") == 0
            and missing.get("complete") is True,
        )

        limited = _search("Locate files with the name invoice", approved_root, result_limit=1)
        run_test(
            "Result limit and truncation metadata",
            limited.get("result_count") == 1
            and limited.get("total_match_count") == 2
            and limited.get("truncated") is True,
        )

        scan_limited = _search(
            "Find all PDF files",
            approved_root,
            max_scan_entries=1,
        )
        run_test(
            "Scan-entry budget",
            scan_limited.get("partial") is True
            and scan_limited.get("stop_reason") == "scan_budget"
            and scan_limited.get("files_and_directories_scanned") <= 1,
        )

        depth_limited = _search(
            "Find all PDF files",
            deep_root,
            max_depth=1,
        )
        run_test(
            "Depth budget",
            depth_limited.get("partial") is True
            and depth_limited.get("depth_limit_reached") is True
            and depth_limited.get("total_count_exact") is False,
        )

        time_limited = _search(
            "Find all JSON files",
            timeout_root,
            max_scan_entries=5000,
            max_seconds=0.01,
        )
        if time_limited.get("stop_reason") == "execution_time":
            run_test(
                "Execution-time budget",
                time_limited.get("partial") is True
                and time_limited.get("elapsed_seconds", 0) >= 0.01,
            )
        else:
            skip_test(
                "Execution-time budget",
                "The temporary fixture completed within the minimum 0.01-second budget on this run.",
            )

        timeout_match_root = temp_root / "timeout-match-root"
        timeout_match_root.mkdir()
        (timeout_match_root / "Resume.pdf").write_bytes(b"first matching fixture")
        for index in range(100):
            (timeout_match_root / f"noise_{index:03}.dat").write_bytes(b"x")

        real_scandir = os.scandir

        def ordered_scandir(path):
            if Path(path) == timeout_match_root:
                with real_scandir(path) as entries:
                    ordered_entries = sorted(
                        entries,
                        key=lambda entry: (entry.name != "Resume.pdf", entry.name),
                    )
                return nullcontext(iter(ordered_entries))
            return real_scandir(path)

        clock_values = iter((0.0, 0.0, 0.0, 0.0, 1.0, 1.0))
        with patch(
            "backend.os_modules.file_locator.os.scandir",
            side_effect=ordered_scandir,
        ), patch(
            "backend.os_modules.file_locator.time",
            SimpleNamespace(monotonic=lambda: next(clock_values, 1.0)),
        ):
            preserved_timeout = _search(
                "Find resume PDF",
                timeout_match_root,
                max_seconds=0.5,
            )
        run_test(
            "Timeout preserves matches found before stopping",
            preserved_timeout.get("stop_reason") == "execution_time"
            and preserved_timeout.get("partial") is True
            and preserved_timeout.get("total_count_exact") is False
            and preserved_timeout.get("total_match_count_lower_bound") == 1
            and [item["name"] for item in _file_results(preserved_timeout)] == ["Resume.pdf"],
        )

        denied = approved_root / "permission-denied"
        denied.mkdir()
        try:
            os.chmod(denied, 0)
            try:
                with os.scandir(denied):
                    pass
                permission_enforced = False
            except PermissionError:
                permission_enforced = True
            if permission_enforced:
                permission_result = _search("Find files named invoice", approved_root)
                run_test(
                    "Permission-denied handling",
                    permission_result.get("partial") is True
                    and permission_result.get("inaccessible_entries", 0) > 0,
                )
            else:
                skip_test(
                    "Permission-denied handling",
                    "The current Windows account can still enumerate the chmod-restricted temporary folder.",
                )
        finally:
            os.chmod(denied, stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)

        unavailable = _search(
            f'Find invoice in "{approved_root / "not-mounted"}"',
            approved_root,
        )
        run_test(
            "Unavailable root handling",
            unavailable.get("success") is False
            and unavailable.get("error_code") == "not_found"
            and unavailable.get("search_root_path") == str(approved_root / "not-mounted"),
            "A missing temporary root was used; physical drive disconnection was not simulated.",
        )

        outside = _search(
            f'Find outside_marker PDF in "{outside_root}"',
            approved_root,
        )
        run_test(
            "Allowed-root validation",
            outside.get("success") is False
            and outside.get("error_code") == "outside_allowed_roots"
            and outside.get("search_root_path") == str(outside_root),
        )

        traversal = _search(
            f'Find outside_marker PDF in "{approved_root}\\..\\outside"',
            approved_root,
        )
        run_test(
            "Path-traversal rejection",
            traversal.get("success") is False
            and traversal.get("error_code") == "path_traversal",
        )

        reparse_target = temp_root / "reparse-target"
        reparse_target.mkdir()
        (reparse_target / "reparse_marker.pdf").write_bytes(b"reparse fixture")
        symlink = approved_root / "symlink-target"
        try:
            os.symlink(str(reparse_target), str(symlink), target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            skip_test("Windows symlink protection", f"Could not create a temporary symlink: {error}")
        else:
            symlink_result = _search("Find reparse_marker PDF", approved_root)
            run_test(
                "Windows symlink protection",
                not any(Path(item["path"]).name == "reparse_marker.pdf" for item in symlink_result.get("results", []))
                and symlink_result.get("skipped_reparse_points", 0) >= 1
                and symlink_result.get("partial") is True,
            )
            symlink.unlink()

        junction = approved_root / "junction-target"
        if os.name != "nt":
            skip_test("Windows junction protection", "Junction behavior can only be validated on Windows.")
        else:
            junction_command = subprocess.run(
                ["cmd.exe", "/c", "mklink", "/J", str(junction), str(reparse_target)],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if junction_command.returncode != 0:
                skip_test(
                    "Windows junction protection",
                    junction_command.stderr.strip() or junction_command.stdout.strip() or "Windows refused temporary junction creation.",
                )
            else:
                junction_validation = validate_analysis_path(str(junction), [approved_root])
                junction_result = _search("Find reparse_marker PDF", approved_root)
                run_test(
                    "Windows junction protection",
                    junction_validation.get("success") is False
                    and junction_validation.get("error_code") == "unsafe_reparse_point"
                    and not any(Path(item["path"]).name == "reparse_marker.pdf" for item in junction_result.get("results", []))
                    and junction_result.get("skipped_reparse_points", 0) >= 1,
                )
                os.rmdir(junction)

        read_only_snapshot = _snapshot(approved_root)
        read_only_search = _search("Find all PDF files", approved_root)
        run_test(
            "Read-only filesystem snapshot",
            read_only_search.get("read_only") is True
            and read_only_search.get("success") is True
            and _snapshot(approved_root) == read_only_snapshot,
            "Snapshot compares fixture paths, sizes, nanosecond mtimes, and SHA-256 values before/after.",
        )

        for command, expected in (
            ("Find my resume PDF", "file_locator"),
            ("Where is my Python project?", "file_locator"),
            ("Search for the electricity bill document", "file_locator"),
            ("Find all Excel files related to sales", "file_locator"),
            ("Find folders named Python", "file_locator"),
            ("Show me all PowerPoint files", "file_locator"),
            ("Find my latest downloaded PDF", "file_locator"),
            ("Find all ZIP files on my laptop", "file_locator"),
            ("Find files", "file_system"),
            ("Search files", "file_system"),
        ):
            routed = route_command(command)
            run_test(
                f"Router intent: {command}",
                routed.get("intent") == expected,
                f"Expected {expected}; received {routed.get('intent')}.",
            )

        folder_navigation_command = (
            f"Show subfolders inside {approved_root / 'Chosen Folder'}"
        )
        run_test(
            "Folder navigation is not parsed as file location",
            parse_locator_request(folder_navigation_command) is None
            and route_command(folder_navigation_command).get("intent") != "file_locator",
        )

        content_route = route_command("Search inside my PDF for invoice")
        run_test(
            "Document-content search remains blocked",
            content_route.get("intent") != "file_locator"
            and parse_locator_request("Search inside my PDF for invoice") is None,
        )
        content_text_route = route_command(
            "Find the word invoice in the contents of my PDF"
        )
        run_test(
            "Document-text query remains blocked",
            content_text_route.get("intent") != "file_locator"
            and parse_locator_request(
                "Find the word invoice in the contents of my PDF"
            ) is None,
        )

        generic_search = execute_command("Find files")
        run_test(
            "Universal file search remains blocked",
            generic_search.get("success") is False,
        )

        delete_permission = check_permission(
            "file_deletion",
            confirmation="CONFIRM FILE_DELETION",
            command="Delete invoice.pdf",
        )
        delete_command = execute_command("Delete invoice.pdf")
        run_test(
            "Destructive-operation rejection",
            delete_permission.get("allowed") is False
            and delete_command.get("success") is False,
        )

        with patch("backend.os_modules.file_locator.get_approved_roots", return_value=[approved_root]):
            command_result = execute_command("Find my resume PDF")
            run_test(
                "Executor allowlist and command integration",
                command_result.get("success") is True
                and any(
                    item.get("intent") == "file_locator"
                    and item.get("executed") is True
                    and item.get("data", {}).get("results")
                    for item in command_result.get("results", [])
                ),
            )

            conversation_context.clear_context()
            typed = pipeline.process_command("Find my resume PDF", speak_aloud=False, source="typed")
            run_test(
                "Typed command dynamic panel",
                typed.get("success") is True
                and typed.get("intent") == "file_locator"
                and typed.get("dynamic_panel", {}).get("type") == "file_locator_panel",
            )

            followup = pipeline.process_command("What is the path?", speak_aloud=False, source="typed")
            run_test(
                "File locator follow-up context",
                followup.get("is_followup") is True
                and followup.get("intent") == "file_locator"
                and str(resume) in followup.get("response", ""),
            )

            conversation_context.clear_context()
            voice_text = pipeline.process_command("Find all PDF files", speak_aloud=False, source="voice")
            run_test(
                "Voice-transcribed text uses the same locator path",
                voice_text.get("success") is True
                and voice_text.get("intent") == "file_locator"
                and voice_text.get("dynamic_panel", {}).get("type") == "file_locator_panel",
            )

            continuation_command = f'Find my resume PDF in "{timeout_match_root}"'
            original_execute_command = pipeline_module.execute_command

            def execute_with_test_budget(
                command,
                confirmation=None,
                folder_context_path=None,
                locator_max_seconds=None,
                locator_max_scan_entries=None,
            ):
                return original_execute_command(
                    command,
                    confirmation=confirmation,
                    folder_context_path=folder_context_path,
                    locator_max_seconds=(
                        0.01 if locator_max_seconds is None else locator_max_seconds
                    ),
                    locator_max_scan_entries=locator_max_scan_entries,
                )

            conversation_context.clear_context()
            pipeline_clock_values = iter((0.0, 0.0, 0.0, 0.0, 1.0, 1.0))
            with patch(
                "backend.os_modules.file_locator.get_approved_roots",
                return_value=[temp_root],
            ):
                with patch(
                    "backend.intelligence.unified_voice_pipeline.execute_command",
                    side_effect=execute_with_test_budget,
                ), patch(
                    "backend.os_modules.file_locator.os.scandir",
                    side_effect=ordered_scandir,
                ), patch(
                    "backend.os_modules.file_locator.time",
                    SimpleNamespace(monotonic=lambda: next(pipeline_clock_values, 1.0)),
                ):
                    initial_partial = pipeline.process_command(
                        continuation_command,
                        speak_aloud=False,
                        source="typed",
                    )

                initial_partial_data = initial_partial.get("dynamic_panel", {}).get("data", {})
                continued_search = pipeline.process_command(
                    "Continue search",
                    speak_aloud=False,
                    source="typed",
                )
                continued_data = continued_search.get("dynamic_panel", {}).get("data", {})
                run_test(
                    "Incomplete search continues with a larger bounded budget",
                    initial_partial_data.get("partial") is True
                    and any(
                        item.get("name") == "Resume.pdf"
                        for item in initial_partial_data.get("results", [])
                    )
                    and continued_search.get("is_followup") is True
                    and continued_search.get("dynamic_panel", {}).get("type") == "file_locator_panel"
                    and continued_data.get("time_limit_seconds", 0)
                    > initial_partial_data.get("time_limit_seconds", 0)
                    and continued_data.get("time_limit_seconds", 61) <= 60
                    and continued_data.get("scan_limit", 0)
                    > initial_partial_data.get("scan_limit", 0)
                    and continued_data.get("scan_limit", 100001) <= 100000
                    and continued_data.get("complete") is True
                    and any(
                        item.get("name") == "Resume.pdf"
                        for item in continued_data.get("results", [])
                    ),
                    "Continued with increased time and entry budgets, still within configured maxima.",
                )
                conversation_context.clear_context()

            api_server = ThreadedHTTPServer(("127.0.0.1", 0), IntelliOSRequestHandler)
            api_thread = threading.Thread(target=api_server.serve_forever, daemon=True)
            api_thread.start()
            api_result = {}
            try:
                payload = json.dumps({
                    "query": "Find my resume PDF",
                    "speak_aloud": False,
                }).encode("utf-8")
                request = Request(
                    f"http://127.0.0.1:{api_server.server_port}/api/command",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(request, timeout=15) as response:
                    api_result = json.loads(response.read().decode("utf-8"))
            except Exception as error:
                api_result = {"success": False, "error": f"{type(error).__name__}: {error}"}
            finally:
                api_server.shutdown()
                api_server.server_close()
                api_thread.join(timeout=5)
            api_panel = api_result.get("dynamic_panel", {})
            api_panel_data = api_panel.get("data", {}) if isinstance(api_panel, dict) else {}
            run_test(
                "Live backend /api/command integration",
                api_result.get("success") is True
                and api_panel.get("type") == "file_locator_panel"
                and any(
                    item.get("path") == str(resume)
                    for item in api_panel_data.get("results", [])
                ),
                api_result.get("error", ""),
            )
        conversation_context.clear_context()

        snapshot_after = _snapshot(approved_root)
        run_test(
            "End-to-end read-only regression snapshot",
            snapshot_after == read_only_snapshot,
            "Temporary test fixture contents remained unchanged across locator, router, and pipeline execution.",
        )

    passed = sum(status == "PASS" for _, status, _ in _TESTS)
    failed = sum(status == "FAIL" for _, status, _ in _TESTS)
    skipped = sum(status == "SKIPPED" for _, status, _ in _TESTS)
    print("\nFile locator validation summary:")
    print(f"  Total: {len(_TESTS)}")
    print(f"  PASS: {passed}")
    print(f"  FAIL: {failed}")
    print(f"  SKIPPED: {skipped}")
    return {
        "success": failed == 0,
        "total": len(_TESTS),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
    }


if __name__ == "__main__":
    result = validate_file_locator()
    raise SystemExit(0 if result["success"] else 1)
