
import platform
import time

from backend.os_modules.disk_io_monitor import get_disk_io_info
from backend.os_modules.storage_device_info import get_storage_device_info
from backend.os_modules.storage_performance_analysis import (
    analyze_storage_performance
)
from backend.os_modules.removable_storage_detection import (
    detect_removable_storage
)


def get_storage_management_report(
    io_sample_interval=1.0,
    include_physical_disks=True,
    performance_sample_count=3,
    performance_sample_interval=1.0,
    detect_removable=True,
    removable_timeout=30
):
    """
    Generate a combined storage and I/O management report.

    All operations are observational and read-only.
    No files or storage devices are modified.
    """

    start_time = time.perf_counter()

    report = {
        "success": False,
        "platform": platform.system(),
        "modules": {},
        "module_status": {},
        "successful_modules": 0,
        "failed_modules": 0,
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    tasks = [
        (
            "disk_io",
            lambda: get_disk_io_info(
                sample_interval=io_sample_interval,
                per_disk=True
            )
        ),
        (
            "storage_devices",
            lambda: get_storage_device_info(
                include_physical_disks=include_physical_disks
            )
        ),
        (
            "storage_performance",
            lambda: analyze_storage_performance(
                sample_count=performance_sample_count,
                sample_interval=performance_sample_interval
            )
        )
    ]

    if detect_removable:
        tasks.append(
            (
                "removable_storage",
                lambda: detect_removable_storage(
                    timeout=removable_timeout
                )
            )
        )

    for module_name, module_function in tasks:
        try:
            module_result = module_function()

            if not isinstance(module_result, dict):
                raise TypeError(
                    "Module did not return a dictionary."
                )

            report["modules"][module_name] = module_result

            module_success = module_result.get("success") is True

            report["module_status"][module_name] = (
                "success" if module_success else "failed"
            )

            if module_success:
                report["successful_modules"] += 1
            else:
                report["failed_modules"] += 1

                report["errors"].append({
                    "module": module_name,
                    "error": module_result.get(
                        "errors",
                        ["Module reported unsuccessful execution."]
                    )
                })

        except Exception as exc:
            report["module_status"][module_name] = "failed"
            report["modules"][module_name] = {
                "success": False,
                "error": f"{type(exc).__name__}: {exc}"
            }

            report["failed_modules"] += 1

            report["errors"].append({
                "module": module_name,
                "error": f"{type(exc).__name__}: {exc}"
            })

    total_modules = len(tasks)

    report["success"] = (
        report["successful_modules"] == total_modules
        and report["failed_modules"] == 0
    )

    report["total_modules"] = total_modules

    report["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    return report
