"""Fixture-only tests for safe folder commands in the shared command pipeline."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from backend.intelligence.command_executor import execute_command
from backend.intelligence.command_router import route_command
from backend.intelligence.conversation_context import conversation_context
from backend.intelligence.safety_manager import check_permission
from backend.intelligence.unified_voice_pipeline import pipeline
from backend.os_modules.filesystem_navigation import is_folder_command


def _snapshot(root: Path) -> dict:
    result = {}
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        for name in directories:
            path = current_path / name
            result[str(path.relative_to(root))] = "directory"
        for name in filenames:
            path = current_path / name
            result[str(path.relative_to(root))] = (
                path.stat().st_size,
                path.stat().st_mtime_ns,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
    return result


def validate_folder_commands():
    tests = []

    def report(name, passed, details=""):
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
        if details:
            print(f"  {details}")
        tests.append(bool(passed))

    with tempfile.TemporaryDirectory(prefix="intellios-command-") as temporary:
        root = Path(temporary) / "Chosen Folder"
        child = root / "Child"
        child.mkdir(parents=True)
        (root / "Example.txt").write_text("actual-fixture-content", encoding="utf-8")
        (child / "Nested.log").write_text("nested-fixture-content", encoding="utf-8")
        before = _snapshot(Path(temporary))

        explicit_command = f"Show files in {root}"
        routed = route_command(explicit_command)
        report(
            "Explicit folder command routes through the approved storage intent",
            routed.get("success") is True
            and routed.get("intent") == "storage_overview"
            and routed.get("matched_keyword") == "folder_navigation",
        )

        direct = execute_command(explicit_command)
        direct_data = direct.get("results", [{}])[0].get("data", {})
        report(
            "Direct executor call lists only the selected directory",
            direct.get("success") is True
            and direct_data.get("success") is True
            and direct_data.get("panel_type") == "folder_browser"
            and any(item.get("name") == "Example.txt" for item in direct_data.get("items", [])),
        )

        conversation_context.clear_context()
        text_result = pipeline.process_command(
            explicit_command,
            speak_aloud=False,
            source="typed",
        )
        report(
            "Typed folder command produces a live folder panel",
            text_result.get("intent") == "storage_overview"
            and text_result.get("dynamic_panel", {}).get("type") == "folder_browser_panel"
            and text_result.get("dynamic_panel", {}).get("data", {}).get("folder_path") == str(root.resolve()),
        )

        count_result = pipeline.process_command(
            "How many files are in this folder?",
            speak_aloud=False,
            source="typed",
        )
        count_data = count_result.get("dynamic_panel", {}).get("data", {})
        report(
            "Folder follow-up reuses the selected path",
            count_result.get("dynamic_panel", {}).get("type") == "folder_counts_panel"
            and count_data.get("folder_path") == str(root.resolve())
            and count_data.get("requested_count_value") == 1,
            (
                f"response={count_result.get('response')!r}; "
                f"panel={count_result.get('dynamic_panel', {}).get('type')}; "
                f"files={count_data.get('requested_count_value')}"
            ),
        )

        voice_flow = pipeline.process_command(
            explicit_command,
            speak_aloud=False,
            source="voice",
        )
        report(
            "Voice-transcript command uses the same folder execution path",
            voice_flow.get("source") == "voice"
            and voice_flow.get("dynamic_panel", {}).get("type") == "folder_browser_panel",
        )

        new_folder = pipeline.process_command(
            f"Show subfolders inside {root}",
            speak_aloud=False,
            source="typed",
        )
        report(
            "New folder request switches selected-folder context",
            new_folder.get("dynamic_panel", {}).get("data", {}).get("folders", [{}])[0].get("name") == "Child",
        )

        largest_result = pipeline.process_command(
            "Show largest files in this folder",
            speak_aloud=False,
            source="typed",
        )
        report(
            "Selected-folder largest-file request reuses context",
            largest_result.get("dynamic_panel", {}).get("type") == "largest_files_panel"
            and largest_result.get("dynamic_panel", {}).get("data", {}).get("folder_path") == str(root.resolve()),
        )

        report(
            "Downloads command is recognized without guessing a path",
            is_folder_command("Open my Downloads folder"),
        )

        report_result = pipeline.process_command(
            f"Give me a storage report for {root}",
            speak_aloud=False,
            source="typed",
        )
        report(
            "Selected-folder storage report uses live APIs and fixture scans",
            report_result.get("dynamic_panel", {}).get("type") == "storage_report_panel"
            and report_result.get("dynamic_panel", {}).get("data", {}).get("folder_path") == str(root.resolve())
            and report_result.get("dynamic_panel", {}).get("data", {}).get("storage_inventory", {}).get("success") is True,
            (
                f"response={report_result.get('response')!r}; "
                f"panel={report_result.get('dynamic_panel', {}).get('type')}; "
                f"folder_analysis={(
                    report_result.get('dynamic_panel', {}).get('data', {}).get('folder_analysis') or {}
                ).get('success')}; "
                f"inventory={(
                    report_result.get('dynamic_panel', {}).get('data', {}).get('storage_inventory') or {}
                ).get('success')}"
            ),
        )

        blocked_search = execute_command(f"Find files in {root}")
        report(
            "Find Files remains blocked through the conversational executor",
            blocked_search.get("success") is False,
        )
        blocked_search_flow = pipeline.process_command(
            f"Find files in {root}",
            speak_aloud=False,
            source="typed",
        )
        blocked_search_execution = blocked_search_flow.get("execution_result") or {}
        report(
            "Find Files remains blocked through the unified command pipeline",
            blocked_search_flow.get("dynamic_panel") is None
            and blocked_search_execution.get("execution_enabled") is False
            and blocked_search_execution.get("blocked_operations", 0) > 0,
            f"execution_status={blocked_search_execution.get('status')}",
        )
        blocked_content = route_command(f"Search document contents in {root}")
        blocked_content_flow = pipeline.process_command(
            f"Search document contents in {root}",
            speak_aloud=False,
            source="typed",
        )
        report(
            "Document-content search does not route to a storage capability",
            blocked_content.get("success") is False
            or blocked_content.get("intent") not in {
                "storage_overview",
                "largest_files",
                "largest_folders",
                "duplicate_files",
            }
            and blocked_content_flow.get("dynamic_panel") is None,
            f"pipeline_panel={blocked_content_flow.get('dynamic_panel') is not None}; "
            f"intent={blocked_content_flow.get('intent')}",
        )

        destructive_intents = (
            "process_termination",
            "terminate_process",
            "service_control",
            "stop_service",
            "start_service",
            "file_deletion",
            "delete_file",
            "file_modification",
            "system_modification",
            "registry_modification",
            "shutdown",
            "restart",
        )
        destructive_blocked = all(
            check_permission(intent, command=intent).get("allowed") is False
            for intent in destructive_intents
        )
        destructive_command = execute_command(f"Delete file {root / 'Example.txt'}")
        report(
            "Destructive/system intents remain blocked",
            destructive_blocked
            and destructive_command.get("success") is False
            and destructive_command.get("status") in {
                "permission_denied",
                "not_understood",
            },
            f"delete command status={destructive_command.get('status')}",
        )

        after = _snapshot(Path(temporary))
        report(
            "Before/after fixture snapshot proves conversational folder commands are read-only",
            before == after,
        )

    conversation_context.clear_context()
    passed = sum(tests)
    failed = len(tests) - passed
    print(f"\nFolder command validation: {passed} PASS, {failed} FAIL")
    return {"success": failed == 0, "passed": passed, "failed": failed}


if __name__ == "__main__":
    validate_folder_commands()
