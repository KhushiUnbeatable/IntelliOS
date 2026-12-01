
import time

from backend.os_modules.storage_manager import (
    get_storage_management_report
)


def validate_storage_management(
    sample_count=2,
    sample_interval=0.5
):
    """
    Validate IntelliOS storage and I/O management modules.

    Performs read-only checks. No files or storage devices
    are modified during validation.
    """

    start_time = time.perf_counter()

    results = {
        "success": False,
        "tests": [],
        "total_tests": 0,
        "passed": 0,
        "failed": 0,
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    def add_test(name, passed, details=""):
        results["tests"].append({
            "test_name": name,
            "status": "PASS" if passed else "FAIL",
            "details": details
        })

        if passed:
            results["passed"] += 1
        else:
            results["failed"] += 1
            results["errors"].append(name)

    # Test 1: Validate configuration
    valid_configuration = (
        isinstance(sample_count, int)
        and not isinstance(sample_count, bool)
        and sample_count >= 1
        and isinstance(sample_interval, (int, float))
        and not isinstance(sample_interval, bool)
        and sample_interval > 0
    )

    add_test(
        "Validation Configuration",
        valid_configuration,
        "Sample count and interval must be positive."
    )

    if not valid_configuration:
        results["total_tests"] = len(results["tests"])
        results["success"] = False
        results["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )
        return results

    # Test 2: Generate integrated storage report
    try:
        report = get_storage_management_report(
            io_sample_interval=sample_interval,
            include_physical_disks=True,
            performance_sample_count=sample_count,
            performance_sample_interval=sample_interval,
            detect_removable=True,
            removable_timeout=30
        )

        add_test(
            "Storage Integration",
            isinstance(report, dict)
            and report.get("success") is True,
            "Combined storage report generated successfully."
            if report.get("success") is True
            else "One or more storage modules failed."
        )

    except Exception as exc:
        report = {}

        add_test(
            "Storage Integration",
            False,
            f"{type(exc).__name__}: {exc}"
        )

    modules = report.get("modules", {})

    # Test 3: Disk I/O Monitoring
    disk_io = modules.get("disk_io", {})

    disk_io_valid = (
        disk_io.get("success") is True
        and isinstance(disk_io.get("system"), dict)
        and isinstance(
            disk_io.get("system", {}).get("cumulative"), dict
        )
        and isinstance(
            disk_io.get("system", {}).get("activity"), dict
        )
        and isinstance(disk_io.get("per_disk"), dict)
    )

    add_test(
        "Disk I/O Monitoring",
        disk_io_valid,
        "Disk counters and activity data structure verified."
    )

    # Test 4: Storage Device Information
    storage = modules.get("storage_devices", {})

    storage_valid = (
        storage.get("success") is True
        and isinstance(storage.get("storage_volumes"), list)
        and isinstance(storage.get("physical_disk_info"), dict)
        and isinstance(
            storage.get("physical_disk_info", {}).get("disks"), list
        )
    )

    add_test(
        "Storage Device Information",
        storage_valid,
        "Volume and physical disk information verified."
    )

    # Test 5: Storage Performance Analysis
    performance = modules.get("storage_performance", {})
    sampling = performance.get("sampling", {})

    performance_valid = (
        performance.get("success") is True
        and sampling.get("requested_samples") == sample_count
        and sampling.get("successful_samples", 0) >= 1
        and isinstance(performance.get("system_performance"), dict)
        and isinstance(performance.get("individual_disks"), dict)
    )

    add_test(
        "Storage Performance Analysis",
        performance_valid,
        "Performance sampling and metrics structure verified."
    )

    # Test 6: Removable Storage Detection
    removable = modules.get("removable_storage", {})

    removable_valid = (
        removable.get("success") is True
        and isinstance(removable.get("removable_volumes"), list)
        and isinstance(removable.get("usb_physical_disks"), list)
        and removable.get("read_only") is True
    )

    add_test(
        "Removable Storage Detection",
        removable_valid,
        "Removable volume and USB disk detection verified."
    )

    # Test 7: Integration Status
    expected_modules = {
        "disk_io",
        "storage_devices",
        "storage_performance",
        "removable_storage"
    }

    module_status = report.get("module_status", {})

    integration_valid = (
        set(module_status.keys()) == expected_modules
        and all(
            module_status.get(name) == "success"
            for name in expected_modules
        )
        and report.get("successful_modules") == 4
        and report.get("failed_modules") == 0
    )

    add_test(
        "Module Integration Status",
        integration_valid,
        "All four storage modules report successful status."
    )

    # Test 8: Read-only Safety
    action_fields = [
        disk_io.get("action_taken", ""),
        storage.get("action_taken", ""),
        performance.get("action_taken", "")
    ]

    read_only_valid = (
        report.get("read_only") is True
        and removable.get("read_only") is True
        and all(
            isinstance(action, str)
            and "read-only" in action.lower()
            for action in action_fields
        )
    )

    add_test(
        "Read-only Safety",
        read_only_valid,
        "Storage operations declare read-only behavior."
    )

    results["total_tests"] = len(results["tests"])
    results["success"] = results["failed"] == 0

    results["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    return results
