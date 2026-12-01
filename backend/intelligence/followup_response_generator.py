
"""
IntelliOS - Follow-up Response Generator

Generates context-aware answers using fresh OS readings
and read-only process inspection results.

This module does not execute or modify OS operations.
"""


# ==================================================
# 1. METRIC EXTRACTION
# ==================================================

def extract_metric(intent, execution_result):
    """Extract the latest metric from an OS execution result."""

    if not isinstance(execution_result, dict):
        return None

    if not execution_result.get("success"):
        return None

    results = execution_result.get("results", [])

    if not isinstance(results, list):
        return None

    for item in results:

        if not isinstance(item, dict):
            continue

        if not item.get("success"):
            continue

        if item.get("intent") != intent:
            continue

        data = item.get("data")

        if intent == "cpu_monitor":

            if not isinstance(data, dict):
                continue

            value = data.get("overall_usage_percent")

            if value is not None:
                return {
                    "name": "CPU",
                    "usage": float(value)
                }

        elif intent == "memory_monitor":

            if not isinstance(data, dict):
                continue

            memory = data.get("physical_memory", {})

            if isinstance(memory, dict):

                value = memory.get("usage_percent")

                if value is not None:
                    return {
                        "name": "RAM",
                        "usage": float(value)
                    }

        elif intent == "disk_monitor":

            if not isinstance(data, list):
                continue

            for disk in data:

                if not isinstance(disk, dict):
                    continue

                value = disk.get("usage_percent")

                if value is not None:
                    return {
                        "name": "Disk",
                        "usage": float(value),
                        "device": disk.get(
                            "device",
                            "Unknown drive"
                        )
                    }

    return None


# ==================================================
# 2. RESOURCE USAGE EVALUATION
# ==================================================

def evaluate_usage(name, usage):
    """Classify resource usage using simple thresholds."""

    if usage < 0 or usage > 100:
        return "unknown"

    if name == "CPU":

        if usage >= 80:
            return "high"

        elif usage >= 60:
            return "moderate"

        return "normal"

    if name == "RAM":

        if usage >= 85:
            return "high"

        elif usage >= 70:
            return "moderate"

        return "normal"

    if name == "Disk":

        if usage >= 90:
            return "high"

        elif usage >= 80:
            return "moderate"

        return "normal"

    return "unknown"


# ==================================================
# 3. METRIC RESPONSES
# ==================================================

def generate_evaluation(metric):

    if metric is None:
        return "I could not retrieve a fresh resource reading."

    name = metric["name"]
    usage = metric["usage"]

    if usage < 0 or usage > 100:
        return f"The {name} reading is outside the valid range."

    status = evaluate_usage(name, usage)

    device = ""

    if name == "Disk":
        device = f" on {metric.get('device', 'your drive')}"

    if status == "high":
        return (
            f"Your current {name} usage{device} is "
            f"{usage:.1f} percent. This is high and may "
            "affect system performance."
        )

    if status == "moderate":
        return (
            f"Your current {name} usage{device} is "
            f"{usage:.1f} percent. This is moderately "
            "high, so it is worth monitoring."
        )

    return (
        f"Your current {name} usage{device} is "
        f"{usage:.1f} percent. This is within a normal range."
    )


def generate_optimization_tips(name):

    tips = {
        "CPU": (
            "To reduce CPU usage, close unnecessary applications, "
            "check background processes, and disable unwanted "
            "startup applications."
        ),

        "RAM": (
            "To reduce RAM usage, close unused applications and "
            "browser tabs, disable unnecessary startup applications, "
            "and avoid running too many programs simultaneously."
        ),

        "Disk": (
            "To reduce disk usage, review large files, uninstall "
            "unused applications, and use Windows Storage settings "
            "to review temporary files before removing anything."
        )
    }

    return tips.get(
        name,
        "I do not have optimization tips for this resource yet."
    )


def generate_explanation(name):

    explanations = {
        "CPU": (
            "High CPU usage can be caused by demanding applications, "
            "background tasks, Windows updates, or multiple programs "
            "running simultaneously."
        ),

        "RAM": (
            "High RAM usage can be caused by many open applications, "
            "browser tabs, background services, or memory-intensive "
            "software."
        ),

        "Disk": (
            "High disk usage can be caused by large files, installed "
            "applications, temporary files, or limited drive capacity."
        )
    }

    return explanations.get(
        name,
        "I cannot explain this resource yet."
    )


# ==================================================
# 4. RESOURCE CONSUMER RESPONSE
# ==================================================

def generate_resource_consumer_response(execution_result):
    """
    Generate a report of top CPU and memory-consuming processes.
    """

    if not isinstance(execution_result, dict):
        return "I could not retrieve process information."

    if not execution_result.get("success"):
        return "Process resource analysis failed."

    results = execution_result.get("results", [])

    if not isinstance(results, list):
        return "Invalid process analysis result."

    process_data = None

    for item in results:

        if not isinstance(item, dict):
            continue

        if (
            item.get("success")
            and item.get("intent") == "process_resource_monitor"
        ):
            process_data = item.get("data")
            break

    if not isinstance(process_data, dict):
        return "I could not retrieve process resource information."

    cpu_data = process_data.get("top_cpu_processes", {})
    memory_data = process_data.get("top_memory_processes", {})

    if not isinstance(cpu_data, dict):
        return "CPU process information is unavailable."

    if not isinstance(memory_data, dict):
        return "Memory process information is unavailable."

    cpu_processes = cpu_data.get("top_processes", [])
    memory_processes = memory_data.get("top_processes", [])

    lines = [
        "Here is your current process resource analysis:"
    ]

    lines.append("\nTop CPU-consuming processes:")

    if cpu_processes:

        for index, process in enumerate(cpu_processes[:5], start=1):

            if not isinstance(process, dict):
                continue

            name = process.get("name", "Unknown process")
            pid = process.get("pid", "Unknown")
            usage = process.get("cpu_percent")

            if usage is None:
                continue

            lines.append(
                f"{index}. {name} (PID: {pid}) - {usage:.2f}% CPU"
            )

    else:
        lines.append("No CPU process information available.")

    lines.append("\nTop memory-consuming processes:")

    if memory_processes:

        for index, process in enumerate(memory_processes[:5], start=1):

            if not isinstance(process, dict):
                continue

            name = process.get("name", "Unknown process")
            pid = process.get("pid", "Unknown")
            memory = process.get("memory_rss_mb")

            if memory is None:
                continue

            lines.append(
                f"{index}. {name} (PID: {pid}) - {memory:.2f} MB"
            )

    else:
        lines.append("No memory process information available.")

    lines.append(
        "\nThis is read-only process analysis. "
        "No processes were modified or terminated."
    )

    return "\n".join(lines)


# ==================================================
# 5. DEEP PROCESS INSPECTION HELPERS
# ==================================================

def _get_inspection_data(inspection_result):
    """
    Extract the process inspection report from the
    command executor response.
    """

    if not isinstance(inspection_result, dict):
        return None

    if not inspection_result.get("success"):
        return None

    # Executor wrapper contains actual report inside data.
    data = inspection_result.get("data")

    if not isinstance(data, dict):
        return None

    # Process manager inspection report.
    if not all(
        key in data
        for key in (
            "process_details",
            "process_activity",
            "resource_usage"
        )
    ):
        return None

    return data


# ==================================================
# 6. DEEP PROCESS EXPLANATION
# ==================================================

def generate_process_explanation_response(
    execution_result,
    resource_type="cpu",
    inspection_result=None
):
    """
    Explain the top resource-consuming process.

    Uses:
    1. Fresh process resource information.
    2. Optional deep process inspection information.

    This function only generates explanations.
    It does not execute OS operations.
    """

    if not isinstance(execution_result, dict):
        return "I could not retrieve the latest process information."

    if not execution_result.get("success"):
        return "I could not retrieve the latest process information."

    results = execution_result.get("results", [])

    if not isinstance(results, list):
        return "Invalid process resource information."

    process_result = next(
        (
            item for item in results
            if (
                isinstance(item, dict)
                and item.get("intent") == "process_resource_monitor"
                and item.get("success")
            )
        ),
        None
    )

    if not process_result:
        return "I could not retrieve process resource information."

    data = process_result.get("data", {})

    if not isinstance(data, dict):
        return "Invalid process resource data."

    if resource_type == "memory":

        process_data = data.get("top_memory_processes", {})
        usage_key = "memory_rss_mb"
        usage_label = "memory"

    else:

        process_data = data.get("top_cpu_processes", {})
        usage_key = "cpu_percent"
        usage_label = "CPU"

    if not isinstance(process_data, dict):
        return f"I could not retrieve {usage_label} process information."

    processes = process_data.get("top_processes", [])

    if not isinstance(processes, list) or not processes:
        return (
            f"I could not find any process currently consuming "
            f"significant {usage_label}."
        )

    top_process = processes[0]

    if not isinstance(top_process, dict):
        return "The top process information is invalid."

    name = top_process.get("name", "Unknown process")
    pid = top_process.get("pid", "Unknown")
    usage = top_process.get(usage_key)

    if usage is None:
        return "The process resource usage value is unavailable."

    if resource_type == "memory":
        usage_description = f"{usage:.2f} MB of memory"
    else:
        usage_description = f"{usage:.2f}% CPU"

    response_lines = [
        (
            f"The process using the most {usage_label} is "
            f"{name} (PID: {pid}), currently using "
            f"{usage_description}."
        ),
        (
            f"This can happen when {name} is performing active work, "
            "running background tasks, or handling a resource-intensive "
            "operation."
        )
    ]

    # ----------------------------------------------
    # DEEP INSPECTION DATA
    # ----------------------------------------------

    inspection = _get_inspection_data(inspection_result)

    if inspection is None:

        response_lines.append(
            "Detailed process inspection is not available yet. "
            "The explanation above is based on resource usage only."
        )

        return "\n\n".join(response_lines)

    details = inspection.get("process_details", {})
    activity = inspection.get("process_activity", {})
    resource = inspection.get("resource_usage", {})

    if not isinstance(details, dict):
        details = {}

    if not isinstance(activity, dict):
        activity = {}

    if not isinstance(resource, dict):
        resource = {}

    # Confirm inspected PID matches selected process.
    inspected_pid = details.get("pid")

    if inspected_pid is not None and str(inspected_pid) != str(pid):

        response_lines.append(
            "The detailed inspection PID does not match the selected "
            "top process. Detailed information has been excluded."
        )

        return "\n\n".join(response_lines)

    response_lines.append("\nAdditional process inspection:")

    # Executable information
    executable = details.get("exe")

    if executable:
        response_lines.append(
            f"- Executable: {executable}"
        )

    # Command line
    command_line = details.get("command_line")

    if command_line:
        response_lines.append(
            f"- Command line: {command_line}"
        )

    # Parent process
    parent = details.get("parent_process")

    if isinstance(parent, dict):

        parent_name = parent.get("name", "Unknown")
        parent_pid = parent.get("pid", "Unknown")

        response_lines.append(
            f"- Parent process: {parent_name} (PID: {parent_pid})"
        )

    # Thread count
    thread_count = activity.get("num_threads")

    if thread_count is not None:
        response_lines.append(
            f"- Active threads: {thread_count}"
        )

    # Open files
    open_files_count = activity.get("open_files_count")

    if open_files_count is not None:
        response_lines.append(
            f"- Open files reported: {open_files_count}"
        )

    # Network connections
    connection_count = activity.get("network_connections_count")

    if connection_count is not None:
        response_lines.append(
            f"- Network connections reported: {connection_count}"
        )

    # Child processes
    child_count = activity.get("child_processes_count")

    if child_count is not None:
        response_lines.append(
            f"- Child processes reported: {child_count}"
        )

    # Detailed resource usage
    cpu_percent = resource.get("cpu_percent")

    if cpu_percent is not None:
        response_lines.append(
            f"- Inspection CPU usage: {cpu_percent:.2f}%"
        )

    memory_mb = resource.get("memory_rss_mb")

    if memory_mb is not None:
        response_lines.append(
            f"- Inspection RAM usage: {memory_mb:.2f} MB"
        )

    response_lines.append(
        "\nInterpretation: These details provide clues about what "
        "the process may be doing. They do not independently prove "
        "the exact cause of its resource consumption."
    )

    response_lines.append(
        "This inspection is read-only. No process was modified, "
        "suspended, resumed, or terminated."
    )

    return "\n".join(response_lines)


# ==================================================
# 7. FOLLOW-UP RESPONSE ROUTER
# ==================================================

def generate_followup_response(
    action,
    intent,
    execution_result=None
):
    """
    Generate a response using a fresh execution result.
    """

    if action == "resource_consumers":
        return generate_resource_consumer_response(
            execution_result
        )

    metric = extract_metric(intent, execution_result)

    if metric is None:
        return (
            "I could not retrieve a fresh reading for this resource. "
            "Please try again."
        )

    if action == "evaluate_metric":
        return generate_evaluation(metric)

    if action == "optimization_tips":
        return generate_optimization_tips(metric["name"])

    if action == "explain_metric":
        return generate_explanation(metric["name"])

    return "I do not understand this follow-up action yet."


# ==================================================
# 8. TEST
# ==================================================

def main():

    print("=" * 55)
    print("INTELLIOS FOLLOW-UP RESPONSE GENERATOR TEST")
    print("=" * 55)

    # Synthetic test data only.
    test_data = {
        "success": True,
        "results": [
            {
                "success": True,
                "intent": "cpu_monitor",
                "data": {
                    "overall_usage_percent": 82.5
                }
            }
        ]
    }

    test_actions = [
        "evaluate_metric",
        "optimization_tips",
        "explain_metric",
        "resource_consumers"
    ]

    for action in test_actions:

        response = generate_followup_response(
            action=action,
            intent="cpu_monitor",
            execution_result=test_data
        )

        print(f"\nAction: {action}")
        print("IntelliOS:", response)

    print("\nTesting missing fresh reading:")

    response = generate_followup_response(
        action="evaluate_metric",
        intent="cpu_monitor",
        execution_result=None
    )

    print("IntelliOS:", response)

    print("\nFollow-up response generator test completed.")


if __name__ == "__main__":
    main()
