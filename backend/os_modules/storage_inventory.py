"""
IntelliOS - Read-only storage inventory.

Uses live Windows volume data and reports capacity only.
It does not enumerate directory contents or modify storage.
"""

from __future__ import annotations

import platform
import time

from backend.os_modules.storage_device_info import get_storage_device_info


def get_storage_inventory():
    """Return a live inventory of mounted storage volumes."""
    start_time = time.perf_counter()
    source = get_storage_device_info(include_physical_disks=False)

    drives = []
    skipped = list(source.get("skipped_volumes", []))

    for volume in source.get("storage_volumes", []):
        mountpoint = volume.get("mountpoint") or ""
        device = volume.get("device") or mountpoint
        total_bytes = volume.get("total_bytes")
        used_bytes = volume.get("used_bytes")
        free_bytes = volume.get("free_bytes")

        if not isinstance(total_bytes, (int, float)) or total_bytes <= 0:
            continue

        if not isinstance(used_bytes, (int, float)):
            used_bytes = 0
        if not isinstance(free_bytes, (int, float)):
            free_bytes = 0

        usage_percent = round((used_bytes / total_bytes) * 100, 2)

        drives.append({
            "name": mountpoint,
            "device": device,
            "mountpoint": mountpoint,
            "filesystem": volume.get("filesystem") or "Unknown",
            "total_bytes": int(total_bytes),
            "used_bytes": int(used_bytes),
            "free_bytes": int(free_bytes),
            "total_gb": round(total_bytes / (1024 ** 3), 2),
            "used_gb": round(used_bytes / (1024 ** 3), 2),
            "free_gb": round(free_bytes / (1024 ** 3), 2),
            "usage_percent": usage_percent,
        })

    drives.sort(
        key=lambda drive: (
            drive["mountpoint"].lower()
            if isinstance(drive["mountpoint"], str)
            else ""
        )
    )

    if not drives:
        return {
            "success": False,
            "platform": platform.system(),
            "drives": [],
            "drive_count": 0,
            "skipped_volumes": skipped,
            "error": source.get("error") or "No accessible storage volumes were found.",
            "execution_time_seconds": round(time.perf_counter() - start_time, 3),
            "read_only": True,
        }

    drive_with_most_free = max(drives, key=lambda drive: drive["free_bytes"])
    drive_with_most_used = max(drives, key=lambda drive: drive["used_bytes"])
    highest_usage = max(drives, key=lambda drive: drive["usage_percent"])

    total_bytes = sum(drive["total_bytes"] for drive in drives)
    used_bytes = sum(drive["used_bytes"] for drive in drives)
    free_bytes = sum(drive["free_bytes"] for drive in drives)

    return {
        "success": True,
        "platform": platform.system(),
        "drives": drives,
        "drive_count": len(drives),
        "summary": {
            "total_bytes": total_bytes,
            "used_bytes": used_bytes,
            "free_bytes": free_bytes,
            "total_gb": round(total_bytes / (1024 ** 3), 2),
            "used_gb": round(used_bytes / (1024 ** 3), 2),
            "free_gb": round(free_bytes / (1024 ** 3), 2),
            "usage_percent": round((used_bytes / total_bytes) * 100, 2) if total_bytes else 0,
            "drive_with_most_free": drive_with_most_free["mountpoint"],
            "drive_with_most_used": drive_with_most_used["mountpoint"],
            "highest_usage": highest_usage["mountpoint"],
            "highest_usage_percent": highest_usage["usage_percent"],
        },
        "skipped_volumes": skipped,
        "skipped_count": len(skipped),
        "execution_time_seconds": round(time.perf_counter() - start_time, 3),
        "read_only": True,
        "action_taken": "Read-only storage inventory. No files or storage devices were modified.",
    }
