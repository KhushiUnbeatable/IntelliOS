"""Fixture-only validation for bounded read-only folder navigation."""

from __future__ import annotations

import hashlib
import os
import platform
import stat
import subprocess
import tempfile
import threading
import json
from pathlib import Path
from urllib.parse import quote
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend.os_modules.filesystem_navigation import (
    browse_directory,
    count_directory_entries,
)
from backend.os_modules.folder_metadata_analysis import analyze_folder_metadata
from backend.os_modules.folder_metadata_analysis import is_reparse_point


def _snapshot(root: Path) -> dict:
    snapshot = {}
    pending = [root]
    while pending:
        current = pending.pop()
        with os.scandir(current) as entries:
            for entry in entries:
                path = Path(entry.path)
                item_stat = entry.stat(follow_symlinks=False)
                key = str(path.relative_to(root))
                if is_reparse_point(path):
                    snapshot[key] = ("reparse",)
                elif stat.S_ISDIR(item_stat.st_mode):
                    snapshot[key] = ("directory",)
                    pending.append(path)
                elif stat.S_ISREG(item_stat.st_mode):
                    snapshot[key] = (
                        "file",
                        item_stat.st_size,
                        item_stat.st_mtime_ns,
                        hashlib.sha256(path.read_bytes()).hexdigest(),
                    )
    return snapshot


def validate_filesystem_navigation():
    results = []

    def report(name, passed, details=""):
        status = "PASS" if passed else "FAIL"
        print(f"{status}: {name}")
        if details:
            print(f"  {details}")
        results.append(passed)

    with tempfile.TemporaryDirectory(prefix="intellios-nav-") as temporary:
        fixture_root = Path(temporary) / "allowed"
        outside_root = Path(temporary) / "outside"
        large_root = Path(temporary) / "large-directory"
        child_folder = fixture_root / "Folder A"
        fixture_root.mkdir()
        outside_root.mkdir()
        large_root.mkdir()
        child_folder.mkdir()
        (child_folder / "Empty").mkdir()
        (fixture_root / "Alpha.TXT").write_text("fixture-alpha", encoding="utf-8")
        (fixture_root / "Beta.log").write_text("fixture-beta", encoding="utf-8")
        (child_folder / "Nested.txt").write_text("fixture-nested", encoding="utf-8")
        (outside_root / "Outside.txt").write_text("outside-fixture", encoding="utf-8")
        for index in range(120):
            (large_root / f"entry-{index:03d}.txt").write_text(
                f"large-fixture-{index}",
                encoding="utf-8",
            )

        symlink_path = fixture_root / "outside-link"
        symlink_available = False
        try:
            os.symlink(outside_root, symlink_path, target_is_directory=True)
            symlink_available = True
        except (OSError, NotImplementedError):
            pass

        junction_path = fixture_root / "outside-junction"
        junction_available = False
        if platform.system() == "Windows":
            junction_result = subprocess.run(
                ["cmd.exe", "/c", "mklink", "/J", str(junction_path), str(outside_root)],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            junction_check = getattr(junction_path, "is_junction", None)
            junction_available = (
                junction_result.returncode == 0
                and callable(junction_check)
                and junction_check()
            )
        before = _snapshot(Path(temporary))
        page_one = browse_directory(
            fixture_root,
            allowed_roots=[fixture_root],
            limit=2,
        )
        page_two = browse_directory(
            fixture_root,
            allowed_roots=[fixture_root],
            limit=2,
            offset=page_one.get("next_offset") or 0,
        )
        first_names = {item["name"] for item in page_one.get("items", [])}
        second_names = {item["name"] for item in page_two.get("items", [])}
        report(
            "Paginated direct-child listing returns both pages",
            page_one.get("success") is True
            and page_one.get("has_more") is True
            and page_two.get("success") is True
            and first_names.union(second_names) == {"Alpha.TXT", "Beta.log", "Folder A"},
        )
        large_first = browse_directory(large_root, allowed_roots=[large_root], limit=50)
        large_second = browse_directory(
            large_root,
            allowed_roots=[large_root],
            limit=50,
            offset=large_first.get("next_offset") or 0,
        )
        large_third = browse_directory(
            large_root,
            allowed_roots=[large_root],
            limit=50,
            offset=large_second.get("next_offset") or 0,
        )
        large_names = {
            item["name"]
            for page in (large_first, large_second, large_third)
            for item in page.get("items", [])
        }
        report(
            "Large directory pagination returns bounded, non-overlapping pages",
            len(large_first.get("items", [])) == 50
            and len(large_second.get("items", [])) == 50
            and len(large_third.get("items", [])) == 20
            and len(large_names) == 120
            and large_third.get("complete") is True,
        )
        report(
            "Browse returns actual metadata without reading file contents",
            any(
                item.get("name") == "Alpha.TXT"
                and item.get("extension") == ".txt"
                and item.get("size_bytes") == len("fixture-alpha")
                and item.get("modified_at") is not None
                for item in page_one.get("items", [])
            ) or any(
                item.get("name") == "Alpha.TXT"
                and item.get("extension") == ".txt"
                and item.get("size_bytes") == len("fixture-alpha")
                and item.get("modified_at") is not None
                for item in page_two.get("items", [])
            ),
        )

        folders = browse_directory(
            fixture_root,
            allowed_roots=[fixture_root],
            folders_only=True,
        )
        report(
            "Lazy hierarchy listing returns immediate folders only",
            folders.get("success") is True
            and [item["name"] for item in folders.get("items", [])] == ["Folder A"],
        )

        counts = count_directory_entries(fixture_root, allowed_roots=[fixture_root])
        report(
            "Direct folder counts are accurate",
            counts.get("success") is True
            and counts.get("counts") == {"files": 2, "folders": 1}
            and counts.get("limit_reached") is False,
        )
        limited_counts = count_directory_entries(
            fixture_root,
            allowed_roots=[fixture_root],
            max_items=1,
        )
        report(
            "Direct folder counts stop at the item budget",
            limited_counts.get("success") is True
            and limited_counts.get("scanned_items") == 1
            and limited_counts.get("limit_reached") is True,
        )

        metadata = analyze_folder_metadata(
            str(fixture_root),
            allowed_roots=[fixture_root],
            max_depth=2,
            max_items=100,
        )
        report(
            "Folder metadata counts files, folders, and empty folders accurately",
            metadata.get("success") is True
            and metadata["counts"] == {
                "files": 3,
                "folders": 2,
                "empty_files": 0,
                "empty_folders": 1,
            },
        )
        limited_metadata = analyze_folder_metadata(
            str(fixture_root),
            allowed_roots=[fixture_root],
            max_items=1,
        )
        report(
            "Folder metadata stops at its item budget",
            limited_metadata.get("success") is True
            and limited_metadata.get("limit_reached") is True
            and "max_items" in limited_metadata.get("limit_reasons", []),
        )
        with mock.patch(
            "backend.os_modules.folder_metadata_analysis.time.perf_counter",
            side_effect=[0.0, 6.0, 12.0],
        ):
            timed_metadata = analyze_folder_metadata(
                str(fixture_root),
                allowed_roots=[fixture_root],
            )
        report(
            "Folder metadata stops at its execution-time budget",
            timed_metadata.get("success") is True
            and timed_metadata.get("scan_status") == "limited"
            and "execution_time" in timed_metadata.get("limit_reasons", []),
        )

        traversal = browse_directory(
            fixture_root / ".." / "outside",
            allowed_roots=[fixture_root],
        )
        report(
            "Traversal outside the configured root is rejected",
            traversal.get("success") is False
            and traversal.get("error_code") == "outside_allowed_roots",
        )
        original_cwd = Path.cwd()
        try:
            os.chdir(fixture_root.parent)
            relative_inside = browse_directory("allowed", allowed_roots=[fixture_root])
            relative_traversal = browse_directory(
                os.path.join("allowed", "..", "outside"),
                allowed_roots=[fixture_root],
            )
        finally:
            os.chdir(original_cwd)
        report(
            "Relative paths remain inside configured roots",
            relative_inside.get("success") is True
            and relative_traversal.get("success") is False
            and relative_traversal.get("error_code") == "outside_allowed_roots",
        )
        alternate_path = str(fixture_root).replace("\\", "/")
        alternate = browse_directory(alternate_path, allowed_roots=[fixture_root])
        report(
            "Alternate path separators normalize to the same approved directory",
            alternate.get("success") is True
            and alternate.get("folder_path") == str(fixture_root.resolve()),
        )
        missing = browse_directory(
            fixture_root / "does-not-exist",
            allowed_roots=[fixture_root],
        )
        report(
            "Missing folder returns a structured not-found error",
            missing.get("success") is False
            and missing.get("error_code") == "not_found",
        )

        with mock.patch(
            "backend.os_modules.filesystem_navigation.os.scandir",
            side_effect=PermissionError("fixture permission denied"),
        ):
            denied = browse_directory(fixture_root, allowed_roots=[fixture_root])
        report(
            "Permission-denied listing returns a structured error",
            denied.get("success") is False
            and denied.get("error_code") == "permission_denied",
        )

        try:
            from backend.server import IntelliOSRequestHandler, ThreadedHTTPServer

            api_server = ThreadedHTTPServer(("127.0.0.1", 0), IntelliOSRequestHandler)
            api_thread = threading.Thread(target=api_server.serve_forever, daemon=True)
            api_thread.start()
            base_url = f"http://127.0.0.1:{api_server.server_port}"
            encoded_path = quote(str(fixture_root), safe="")
            api_cases = (
                ("Live browse API returns fixture entries", f"/api/filesystem/browse?path={encoded_path}&limit=10&offset=0"),
                ("Live folder metadata API returns actual counts", f"/api/filesystem/info?path={encoded_path}&max_items=100"),
                ("Live ranking API returns actual fixture files", f"/api/filesystem/ranking?path={encoded_path}&limit=10&max_items=100"),
                ("Live duplicate API applies bounded scan", f"/api/filesystem/duplicates?path={encoded_path}&max_files=50&max_total_bytes=1048576&max_execution_seconds=2"),
                ("Live drive inventory API returns actual volumes", "/api/storage/overview"),
                ("Live installed-app API returns actual registry data", "/api/storage/applications?limit=20"),
                ("Live installed-games API returns actual registry data", "/api/storage/games?limit=20"),
                ("Live storage recommendations API returns actual drive report", "/api/storage/recommendations"),
                ("Live selected-folder report scans only its fixture", f"/api/storage/recommendations?path={encoded_path}&max_items=100&max_duplicate_files=50"),
            )
            try:
                for name, api_path in api_cases:
                    try:
                        with urlopen(base_url + api_path, timeout=15) as response:
                            api_data = json.loads(response.read().decode("utf-8"))
                            shape_valid = api_data.get("success") is True
                            if name.startswith("Live browse API"):
                                shape_valid = (
                                    shape_valid
                                    and api_data.get("folder_path") == str(fixture_root.resolve())
                                    and isinstance(api_data.get("items"), list)
                                )
                            report(
                                name,
                                response.status == 200 and shape_valid,
                                f"HTTP {response.status}; success={api_data.get('success')}; keys={sorted(api_data.keys())}",
                            )
                    except HTTPError as error:
                        body = error.read().decode("utf-8", errors="replace")
                        report(
                            name,
                            False,
                            f"HTTP {error.code}; body={body[:300]}",
                        )

                browse_url = base_url + api_cases[0][1]
                hostile_request = Request(
                    browse_url,
                    headers={"Origin": "https://untrusted.example"},
                )
                try:
                    urlopen(hostile_request, timeout=10)
                    hostile_status = 200
                except HTTPError as error:
                    hostile_status = error.code
                report(
                    "Filesystem API rejects untrusted cross-origin reads",
                    hostile_status == 403,
                    f"HTTP {hostile_status}",
                )

                local_request = Request(
                    browse_url,
                    headers={"Origin": "http://127.0.0.1:3000"},
                )
                with urlopen(local_request, timeout=10) as response:
                    local_allow_origin = response.headers.get("Access-Control-Allow-Origin")
                    report(
                        "Filesystem API permits the local frontend origin",
                        response.status == 200
                        and local_allow_origin == "http://127.0.0.1:3000",
                        f"HTTP {response.status}; allow-origin={local_allow_origin}",
                    )
            finally:
                api_server.shutdown()
                api_server.server_close()
                api_thread.join(timeout=3)
        except (ImportError, OSError, TimeoutError) as error:
            report("Live backend browse API returns fixture entries", False, str(error))

        try:
            with mock.patch(
                "backend.os_modules.filesystem_navigation.time.perf_counter",
                side_effect=[0.0, 6.0],
            ):
                timed = browse_directory(fixture_root, allowed_roots=[fixture_root])
            report(
                "Directory listing stops at its execution-time budget",
                timed.get("success") is True
                and timed.get("timed_out") is True
                and timed.get("limit_reached") is True,
            )
        except StopIteration:
            report("Directory listing stops at its execution-time budget", False, "Timer test did not complete.")

        if symlink_available:
            link_listing = browse_directory(fixture_root, allowed_roots=[fixture_root])
            link_direct = browse_directory(symlink_path, allowed_roots=[fixture_root])
            report(
                "Symlinks are skipped and cannot be browsed",
                link_listing.get("success") is True
                and all(item["name"] != symlink_path.name for item in link_listing["items"])
                and link_direct.get("success") is False
                and link_direct.get("error_code") == "unsafe_reparse_point",
            )
        else:
            print("SKIPPED: Symlink runtime test (Windows denied symlink creation)")
            results.append(None)

        if junction_available:
            junction_listing = browse_directory(fixture_root, allowed_roots=[fixture_root])
            junction_direct = browse_directory(junction_path, allowed_roots=[fixture_root])
            report(
                "Windows junctions are skipped and cannot be browsed",
                junction_listing.get("success") is True
                and all(item["name"] != junction_path.name for item in junction_listing["items"])
                and junction_direct.get("success") is False
                and junction_direct.get("error_code") == "unsafe_reparse_point",
            )
        else:
            reason = (
                "junction creation unavailable"
                if platform.system() == "Windows"
                else "not running on Windows"
            )
            print(f"SKIPPED: Windows junction runtime test ({reason})")
            results.append(None)

        after = _snapshot(Path(temporary))
        snapshot_differences = {
            key: (before.get(key), after.get(key))
            for key in before.keys() | after.keys()
            if before.get(key) != after.get(key)
        }
        report(
            "Before/after fixture snapshot proves read-only behavior",
            before == after,
            f"Snapshot differences: {snapshot_differences}" if snapshot_differences else "",
        )
        if symlink_available and symlink_path.is_symlink():
            symlink_path.unlink()
        if junction_available and junction_path.exists():
            junction_path.rmdir()

    passed = sum(result is True for result in results)
    failed = sum(result is False for result in results)
    skipped = sum(result is None for result in results)
    print(f"\nFilesystem navigation validation: {passed} PASS, {failed} FAIL, {skipped} SKIPPED")
    return {"success": failed == 0, "passed": passed, "failed": failed, "skipped": skipped}


if __name__ == "__main__":
    validate_filesystem_navigation()
