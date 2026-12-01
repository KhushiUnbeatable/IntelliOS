
from datetime import datetime, timezone

from backend.os_modules.memory_analysis import (
    get_memory_analysis
)

from backend.os_modules.memory_monitoring import (
    monitor_memory
)

from backend.os_modules.memory_process_analysis import (
    get_process_memory_usage,
    get_top_memory_processes
)


def get_memory_management_report(
    pid=None,
    top_limit=5,
    sample_count=3,
    interval=1.0,
    high_usage_threshold=80.0
):
    """
    Generate a combined memory management report.

    Includes:
    1. Physical and virtual memory analysis
    2. Memory usage monitoring and trends
    3. Top RAM-consuming processes
    4. Optional details of a specific process

    This function only reads system information.
    It does not modify or terminate any process.
    """

    # Validate top_limit
    if (
        isinstance(top_limit, bool)
        or not isinstance(top_limit, int)
        or top_limit <= 0
    ):
        return {
            "success": False,
            "error": "top_limit must be a positive integer."
        }

    # Validate sample_count
    if (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or not 2 <= sample_count <= 100
    ):
        return {
            "success": False,
            "error": "sample_count must be between 2 and 100."
        }

    # Validate interval
    if (
        isinstance(interval, bool)
        or not isinstance(interval, (int, float))
        or not 0.1 <= interval <= 60
    ):
        return {
            "success": False,
            "error": "interval must be between 0.1 and 60 seconds."
        }

    # Validate high usage threshold
    if (
        isinstance(high_usage_threshold, bool)
        or not isinstance(high_usage_threshold, (int, float))
        or not 1 <= high_usage_threshold <= 100
    ):
        return {
            "success": False,
            "error": "high_usage_threshold must be between 1 and 100."
        }

    # Validate optional PID
    if pid is not None:
        if (
            isinstance(pid, bool)
            or not isinstance(pid, int)
            or pid <= 0
        ):
            return {
                "success": False,
                "error": "PID must be a positive integer."
            }

    try:
        # 1. Overall memory analysis
        memory_analysis = get_memory_analysis()

        # 2. Repeated memory monitoring
        memory_monitoring = monitor_memory(
            sample_count=sample_count,
            interval=interval,
            high_usage_threshold=high_usage_threshold
        )

        # 3. Top memory-consuming processes
        top_processes = get_top_memory_processes(
            limit=top_limit
        )

        # 4. Optional specific process analysis
        process_details = None

        if pid is not None:
            process_details = get_process_memory_usage(pid)

        # Check module results
        module_results = [
            memory_analysis,
            memory_monitoring,
            top_processes
        ]

        if process_details is not None:
            module_results.append(process_details)

        all_successful = all(
            isinstance(result, dict)
            and result.get("success") is True
            for result in module_results
        )

        return {
            "success": all_successful,
            "generated_at": datetime.now().astimezone().isoformat(),

            "memory_analysis": memory_analysis,

            "memory_monitoring": memory_monitoring,

            "top_memory_processes": top_processes,

            "specific_process": process_details,

            "configuration": {
                "top_limit": top_limit,
                "sample_count": sample_count,
                "interval_seconds": interval,
                "high_usage_threshold": high_usage_threshold
            }
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }
