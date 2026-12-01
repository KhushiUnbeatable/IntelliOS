
import psutil

from backend.os_modules.process_details import get_process_details
from backend.os_modules.process_search import search_processes
from backend.os_modules.process_tree import get_process_tree

from backend.os_modules.process_resource_analysis import (
    get_process_resource_usage,
    get_top_cpu_processes,
    get_top_memory_processes,
    get_logical_cpu_count
)

from backend.os_modules.process_control import (
    suspend_process,
    resume_process,
    get_termination_preview
)

from backend.os_modules.process_activity import (
    get_process_activity
)

def get_process_overview(pid):
    """Retrieve detailed information about one process."""

    return get_process_details(pid)


def find_processes(query):
    """Search processes using a name or PID."""

    return search_processes(query)


def get_process_hierarchy(pid):
    """Retrieve parent-child process hierarchy."""

    return get_process_tree(pid)


def get_process_resource_report(pid, sample_interval=0.5):
    """Retrieve CPU and memory usage of a specific process."""

    return get_process_resource_usage(
        pid,
        sample_interval=sample_interval
    )
    
def get_process_inspection_report(pid, sample_interval=0.5):
    """
    Combine process details, activity and resource usage.
    Read-only inspection.
    """

    return {
        "process_details": get_process_overview(pid),

        "process_activity": get_process_activity(pid),

        "resource_usage": get_process_resource_report(
            pid,
            sample_interval=sample_interval
        )
    }


def get_top_resource_consumers(limit=10, sample_interval=0.5):
    """Retrieve processes consuming the most CPU and RAM."""

    return {
        "logical_cpu_count": get_logical_cpu_count(),
        "top_cpu_processes": get_top_cpu_processes(
            limit=limit,
            sample_interval=sample_interval
        ),
        "top_memory_processes": get_top_memory_processes(
            limit=limit
        )
    }


def suspend_managed_process(pid, confirm=False):
    """Request a safeguarded process suspension."""

    return suspend_process(pid, confirm=confirm)


def resume_managed_process(pid, confirm=False):
    """Request a safeguarded process resume."""

    return resume_process(pid, confirm=confirm)


def preview_process_termination(pid):
    """Preview termination without executing it."""

    return get_termination_preview(pid)


def get_process_management_report(pid, limit=5):
    """Combine process information into one report."""

    return {
        "process_details": get_process_overview(pid),
        "process_hierarchy": get_process_hierarchy(pid),
        "resource_usage": get_process_resource_report(pid),
        "top_resource_consumers": get_top_resource_consumers(
            limit=limit
        )
    }


if __name__ == "__main__":

    print("\n===== INTELLIOS PROCESS MANAGER TEST =====")

    current_pid = psutil.Process().pid

    print("\n--- Process Overview ---")
    overview = get_process_overview(current_pid)
    print(overview)
    
    print("\n--- Deep Process Inspection ---")

    inspection = get_process_inspection_report(
        current_pid,
        sample_interval=0.3
    )

    for section, data in inspection.items():
        print(f"\n{section.upper()}:")
        print(data)


    print("\n--- Process Search ---")
    search_result = find_processes("python")
    print(search_result)

    print("\n--- Process Hierarchy ---")
    hierarchy = get_process_hierarchy(current_pid)
    print(hierarchy)

    print("\n--- Process Resource Usage ---")
    resource_report = get_process_resource_report(
        current_pid,
        sample_interval=0.3
    )
    print(resource_report)

    print("\n--- Top Resource Consumers ---")
    top_resources = get_top_resource_consumers(
        limit=5,
        sample_interval=0.3
    )
    print(top_resources)

    print("\n--- Suspend Confirmation Check ---")
    suspend_result = suspend_managed_process(current_pid)
    print(suspend_result)

    print("\n--- Resume Confirmation Check ---")
    resume_result = resume_managed_process(current_pid)
    print(resume_result)

    print("\n--- Termination Preview ---")
    termination_preview = preview_process_termination(
        current_pid
    )
    print(termination_preview)

    print("\n===== PROCESS MANAGER TEST COMPLETED =====")
