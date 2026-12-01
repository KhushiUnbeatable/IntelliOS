"""
Read-only storage recommendations and report generation.

The module uses live drive measurements and explicitly requested folder analysis.
It never deletes, moves, modifies, or recommends destructive automatic actions.
"""

from __future__ import annotations

import platform
import time
from pathlib import Path

from backend.os_modules.storage_inventory import get_storage_inventory
from backend.os_modules.file_ranking_analysis import analyze_file_ranking
from backend.os_modules.duplicate_detection import detect_duplicate_files
from backend.os_modules.junk_detection import detect_junk_files
from backend.os_modules.application_inventory import get_installed_applications


def _bytes_to_gb(value):
    return round(value / (1024 * 1024 * 1024), 3)


def generate_storage_report(
    folder_path=None,
    large_file_threshold_bytes=1024 * 1024 * 1024,
    heavy_folder_threshold_bytes=1024 * 1024 * 1024,
    result_limit=20,
    max_items=10000,
    max_duplicate_files=5000,
    allowed_roots=None,
):
    """Generate a read-only storage report and understandable recommendations."""
    start_time = time.perf_counter()

    integer_limits = (
        ("large_file_threshold_bytes", large_file_threshold_bytes, 1, 1024 * 1024 * 1024 * 1024),
        ("heavy_folder_threshold_bytes", heavy_folder_threshold_bytes, 1, 1024 * 1024 * 1024 * 1024),
        ("result_limit", result_limit, 1, 100),
        ("max_items", max_items, 1, 100000),
        ("max_duplicate_files", max_duplicate_files, 1, 100000),
    )
    for name, value, minimum, maximum in integer_limits:
        if isinstance(value, bool) or not isinstance(value, int):
            return {"success": False, "error": f"{name} must be an integer."}
        if value < minimum or value > maximum:
            return {"success": False, "error": f"{name} must be between {minimum} and {maximum}."}

    inventory = get_storage_inventory()
    recommendations = []
    findings = []

    if inventory["success"]:
        for drive in inventory["drives"]:
            usage = drive["usage_percent"]
            free_gb = drive["free_gb"]

            if usage >= 90:
                recommendations.append({
                    "severity": "high",
                    "category": "drive_capacity",
                    "title": f"{drive['mountpoint']} is almost full",
                    "reason": f"{usage:.2f}% used, with only {free_gb:.2f} GB free.",
                    "action": "Review largest files and folders before deciding what to remove.",
                })
            elif usage >= 80:
                recommendations.append({
                    "severity": "medium",
                    "category": "drive_capacity",
                    "title": f"{drive['mountpoint']} has high storage usage",
                    "reason": f"{usage:.2f}% used and {free_gb:.2f} GB remains.",
                    "action": "Review storage-heavy folders and duplicate candidates.",
                })
    else:
        recommendations.append({
            "severity": "high",
            "category": "storage_inventory",
            "title": "Live drive inventory is unavailable",
            "reason": inventory.get("error", "No accessible drives were returned."),
            "action": "Check drive permissions or reconnect unavailable storage.",
        })

    folder_analysis = None
    duplicate_analysis = None
    junk_analysis = None

    if folder_path:
        if allowed_roots is None:
            project_root = Path(__file__).resolve().parents[2]
            allowed_roots = [project_root]
            user_profile = __import__("os").environ.get("USERPROFILE")
            if user_profile:
                allowed_roots.append(Path(user_profile))

        folder_analysis = analyze_file_ranking(
            folder_path,
            allowed_roots=allowed_roots,
            result_limit=result_limit,
            max_items=max_items,
        )

        if folder_analysis["success"]:
            unusually_large = [
                item for item in folder_analysis["largest_files"]
                if item["size_bytes"] >= large_file_threshold_bytes
            ]
            heavy_folders = [
                item for item in folder_analysis["largest_folders"]
                if item["size_bytes"] >= heavy_folder_threshold_bytes
            ]

            for item in unusually_large:
                findings.append({
                    "severity": "medium",
                    "category": "large_file",
                    "title": f"Large file: {item['name']}",
                    "path": item["path"],
                    "size_bytes": item["size_bytes"],
                    "size_gb": _bytes_to_gb(item["size_bytes"]),
                    "reason": "File size exceeds the configured unusually-large threshold.",
                })

            for item in heavy_folders:
                findings.append({
                    "severity": "medium",
                    "category": "heavy_folder",
                    "title": f"Storage-heavy folder: {item['name']}",
                    "path": item["path"],
                    "size_bytes": item["size_bytes"],
                    "size_gb": _bytes_to_gb(item["size_bytes"]),
                    "reason": "Folder size exceeds the configured storage-heavy threshold.",
                })

            duplicate_analysis = detect_duplicate_files(
                folder_path,
                max_files=max_duplicate_files,
                allowed_roots=allowed_roots,
                max_total_bytes=1024 * 1024 * 1024,
                max_execution_seconds=30,
            )

            if duplicate_analysis["success"]:
                if duplicate_analysis["total_duplicate_groups"]:
                    findings.append({
                        "severity": "medium",
                        "category": "duplicates",
                        "title": "Duplicate file groups were found",
                        "count": duplicate_analysis["total_duplicate_groups"],
                        "potential_duplicate_size_bytes": duplicate_analysis["potential_duplicate_size_bytes"],
                        "potential_duplicate_size_gb": _bytes_to_gb(
                            duplicate_analysis["potential_duplicate_size_bytes"]
                        ),
                        "reason": "Identical content may be repeated across multiple paths.",
                    })
                    recommendations.append({
                        "severity": "medium",
                        "category": "duplicates",
                        "title": "Review duplicate file groups",
                        "reason": "Duplicate content can consume recoverable storage.",
                        "action": "Inspect the listed groups manually; IntelliOS will not delete duplicates.",
                    })

                if duplicate_analysis["scan_status"] != "completed":
                    recommendations.append({
                        "severity": "low",
                        "category": "partial_scan",
                        "title": "Duplicate scan completed only partially",
                        "reason": f"Stopped due to: {', '.join(duplicate_analysis['stopped_reasons']) or 'a configured limit'}.",
                        "action": "Repeat with a narrower folder or larger explicit budget.",
                    })

            junk_analysis = detect_junk_files(
                folder_path,
                result_limit=result_limit,
                max_items=min(max_items, 10000),
                max_depth=10,
                max_execution_seconds=5,
                allowed_roots=allowed_roots,
            )

            if junk_analysis["success"]:
                if junk_analysis["candidate_files_found"] > 0:
                    findings.append({
                        "severity": "low",
                        "category": "temporary_or_empty",
                        "title": "Temporary, backup, cache, log, or empty candidates were found",
                        "count": junk_analysis["candidate_files_found"],
                        "candidate_size_bytes": junk_analysis["candidate_size_bytes"],
                        "candidate_size_gb": _bytes_to_gb(junk_analysis["candidate_size_bytes"]),
                        "reason": "Candidate files matched existing read-only junk detection rules.",
                    })
                if junk_analysis.get("limit_reached"):
                    recommendations.append({
                        "severity": "low",
                        "category": "partial_scan",
                        "title": "Junk-candidate scan was limited",
                        "reason": "The scan reached its configured item, depth, or execution-time budget.",
                        "action": "Choose a narrower folder before requesting another bounded report.",
                    })
        else:
            recommendations.append({
                "severity": "low",
                "category": "folder_analysis",
                "title": "Folder analysis was unavailable",
                "reason": folder_analysis.get("error", "Folder could not be analyzed."),
                "action": "Choose an allowed folder and retry.",
            })

    if not findings and not recommendations:
        recommendations.append({
            "severity": "low",
            "category": "status",
            "title": "No immediate storage problem was detected",
            "reason": "Live drive data did not cross warning thresholds and no explicit folder findings were returned.",
            "action": "Continue monitoring; no cleanup action was taken.",
        })

    return {
        "success": True,
        "platform": platform.system(),
        "folder_path": (
            folder_analysis.get("folder_path")
            if isinstance(folder_analysis, dict) and folder_analysis.get("success")
            else str(folder_path) if folder_path else None
        ),
        "storage_inventory": inventory,
        "folder_analysis": folder_analysis,
        "duplicate_analysis": duplicate_analysis,
        "junk_analysis": junk_analysis,
        "findings": findings,
        "recommendations": recommendations,
        "thresholds": {
            "large_file_threshold_bytes": large_file_threshold_bytes,
            "heavy_folder_threshold_bytes": heavy_folder_threshold_bytes,
        },
        "partial": bool(
            (folder_analysis is not None and folder_analysis.get("limit_reached"))
            or (
                duplicate_analysis is not None
                and duplicate_analysis.get("scan_status") != "completed"
            )
            or (junk_analysis is not None and junk_analysis.get("limit_reached"))
        ),
        "scan_limits": {
            "max_items": max_items,
            "max_duplicate_files": max_duplicate_files,
            "max_duplicate_bytes": 1024 * 1024 * 1024,
            "max_duplicate_seconds": 30,
            "max_junk_seconds": 5,
        },
        "execution_time_seconds": round(time.perf_counter() - start_time, 3),
        "read_only": True,
        "action_taken": "Read-only storage analysis. No files or folders were deleted or modified.",
    }

