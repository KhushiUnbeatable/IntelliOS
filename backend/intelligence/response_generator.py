
"""
IntelliOS - Natural Language Response Generator

Converts OS module execution results into readable responses.
"""


def generate_response(execution_result):
    """
    Convert Command Executor output into a natural-language response.
    """

    if not isinstance(execution_result, dict):
        return "I could not understand the execution result."

    if not execution_result.get("success", False):
        message = execution_result.get(
            "message",
            "The requested operation could not be completed."
        )
        return f"Sorry, {message}"

    results = execution_result.get("results", [])

    if not results:
        return "The operation completed, but no system data was returned."

    responses = []

    for item in results:

        if not isinstance(item, dict):
            continue

        if not item.get("success", False):
            responses.append(
                f"I could not retrieve data for {item.get('intent', 'the requested operation')}."
            )
            continue

        intent = item.get("intent")
        data = item.get("data", {})

        if not isinstance(data, (dict, list)):
            continue

        response = generate_single_response(intent, data)

        if response:
            responses.append(response)

    if not responses:
        return "The operation completed, but I could not generate a response."

    return " ".join(responses)


def generate_single_response(intent, data):
    """
    Generate a response for an individual OS module.
    """

    if intent == "cpu_monitor":

        usage = data.get("overall_usage_percent")

        if usage is None:
            return "CPU usage information is currently unavailable."

        return (
            f"Your current CPU usage is {usage} percent. "
            f"You have {data.get('physical_cores', 'unknown')} physical cores "
            f"and {data.get('logical_cores', 'unknown')} logical cores."
        )

    if intent == "memory_monitor":

        physical_memory = data.get("physical_memory", {})
        memory_pressure = data.get("memory_pressure", {})

        usage = physical_memory.get("usage_percent")
        total = physical_memory.get("total_gb")
        used = physical_memory.get("used_gb")
        available = physical_memory.get("available_gb")

        if usage is None:
            return "Memory usage information is currently unavailable."

        response = (
            f"You are currently using {usage} percent of your RAM. "
        )

        if used is not None and total is not None:
            response += (
                f"Out of {total} gigabytes, "
                f"{used} gigabytes are currently being used. "
            )

        if available is not None:
            response += (
                f"You have {available} gigabytes of RAM available. "
            )

        pressure_status = memory_pressure.get("status")

        if pressure_status:
            response += (
                f"Your memory pressure is {pressure_status}."
            )

        return response.strip()

    if intent == "disk_monitor":

        if not isinstance(data, list) or not data:
            return "Disk information is currently unavailable."

        responses = []

        for disk in data:

            if not isinstance(disk, dict):
                continue

            device = disk.get("device", "Unknown drive")
            total = disk.get("total_gb")
            used = disk.get("used_gb")
            free = disk.get("free_gb")
            usage = disk.get("usage_percent")

            response = f"Your {device} drive"

            if usage is not None:
                response += f" is currently {usage} percent full."

            if total is not None:
                response += f" Total storage is {total} gigabytes."

            if used is not None:
                response += f" Used storage is {used} gigabytes."

            if free is not None:
                response += f" You have {free} gigabytes of free space."

            responses.append(response)

        return " ".join(responses) if responses else (
            "Disk information could not be processed."
        )

    if intent == "storage_overview":
        if isinstance(data, dict) and data.get("success") is False:
            return data.get("error", "The requested folder operation could not be completed.")
        if isinstance(data, dict):
            panel_type = data.get("panel_type")
            folder_path = data.get("folder_path", "the selected folder")
            if panel_type == "folder_browser":
                item_count = len(data.get("items", []))
                more = " There are more entries to load." if data.get("has_more") else ""
                partial = " The listing was limited by a scan budget." if data.get("limit_reached") else ""
                return f"Opened {folder_path} and listed {item_count} immediate item(s).{more}{partial}"
            if panel_type == "folder_counts":
                count = data.get("requested_count_value", 0)
                requested = data.get("requested_count", "items")
                if data.get("limit_reached"):
                    return f"I counted at least {count} {requested} in {folder_path}; the scan reached its limit."
                return f"There are {count} {requested} directly inside {folder_path}."
            if panel_type == "largest_files":
                files = data.get("largest_files", [])
                if files:
                    return (
                        f"The largest file found in {folder_path} is "
                        f"{files[0].get('name')} at {files[0].get('size_mb', 0)} megabytes."
                    )
                return f"No files were found in the bounded scan of {folder_path}."
            if panel_type == "largest_folders":
                folders = data.get("largest_folders", [])
                if folders:
                    return (
                        f"The largest folder found in {folder_path} is "
                        f"{folders[0].get('name')} at {folders[0].get('size_mb', 0)} megabytes."
                    )
                return f"No subfolders were found in the bounded scan of {folder_path}."
            if panel_type == "storage_report":
                recommendation_count = len(data.get("recommendations", []))
                findings_count = len(data.get("findings", []))
                partial = " The report is partial because a scan limit was reached." if data.get("partial") else ""
                return (
                    f"The read-only report for {folder_path} contains "
                    f"{findings_count} finding(s) and {recommendation_count} recommendation(s).{partial}"
                )

        drives = data.get("drives", []) if isinstance(data, dict) else []
        if not drives:
            return "Storage information is currently unavailable."
        summary = data.get("summary", {})
        return (
            f"You have {len(drives)} accessible drive(s). "
            f"Overall storage usage is {summary.get('usage_percent', 0)} percent."
        )

    if intent == "storage_applications":
        count = data.get("application_count", 0) if isinstance(data, dict) else 0
        return f"I found {count} installed application entries."

    if intent == "storage_games":
        count = data.get("game_count", 0) if isinstance(data, dict) else 0
        return f"I found {count} confidently detectable installed game entries."

    if intent == "largest_files":
        files = data.get("largest_files", []) if isinstance(data, dict) else []
        if not files:
            return "No largest files were found in the bounded workspace scan."
        top = files[0]
        return f"The largest found file is {top.get('name')} at {top.get('size_mb', 0)} megabytes."

    if intent == "largest_folders":
        folders = data.get("largest_folders", []) if isinstance(data, dict) else []
        if not folders:
            return "No largest folders were found in the bounded workspace scan."
        top = folders[0]
        return f"The largest found folder is {top.get('name')} at {top.get('size_mb', 0)} megabytes."

    if intent == "duplicate_files":
        groups = data.get("total_duplicate_groups", 0) if isinstance(data, dict) else 0
        return f"The bounded duplicate scan found {groups} duplicate file group(s)."

    if intent == "storage_recommendations":
        recommendations = data.get("recommendations", []) if isinstance(data, dict) else []
        if not recommendations:
            return "No storage recommendations were returned."
        return f"I generated {len(recommendations)} storage recommendation(s)."

    if intent == "file_locator":
        if not isinstance(data, dict):
            return "File and folder location results are unavailable."
        if data.get("success") is False:
            return data.get("error", "The requested file or folder search could not be completed.")

        result_count = data.get("result_count", 0)
        if not result_count:
            if data.get("partial"):
                return "No matches were found in the accessible portion searched; the scan was incomplete."
            return "No matching file or folder names were found in the scanned locations."

        if data.get("total_count_exact"):
            total = data.get("total_match_count", result_count)
            summary = f"I found {total} matching file or folder result(s)."
            if data.get("truncated"):
                summary = f"Showing {result_count} of {total} matching file or folder result(s)."
        else:
            lower_bound = data.get("total_match_count_lower_bound", result_count)
            summary = f"I found at least {lower_bound} matching file or folder result(s), but the scan was incomplete."

        if data.get("stop_reason") == "scan_budget":
            summary += " The configured scan limit was reached."
        elif data.get("stop_reason") == "execution_time":
            summary += " The configured time limit was reached."
        elif data.get("depth_limit_reached"):
            summary += " Some deeper folders were not scanned."
        elif data.get("inaccessible_entries"):
            summary += " Some inaccessible locations were skipped."
        return summary

    if intent == "network_monitor":

        if not isinstance(data, list) or not data:
            return "Network information is currently unavailable."

        active_interfaces = [
            interface
            for interface in data
            if isinstance(interface, dict)
            and interface.get("is_up") is True
        ]

        if not active_interfaces:
            return "No active network interfaces were found."

        responses = []

        for interface in active_interfaces:

            name = interface.get("interface", "Unknown interface")
            received = interface.get("bytes_received_mb")
            sent = interface.get("bytes_sent_mb")
            speed = interface.get("speed_mbps")

            response = f"Your {name} network interface is active."

            if received is not None:
                response += (
                    f" It has received {received} megabytes of data."
                )

            if sent is not None:
                response += (
                    f" It has sent {sent} megabytes of data."
                )

            if speed is not None:
                response += (
                    f" Its reported interface speed is {speed} megabits per second."
                )

            responses.append(response)

        return " ".join(responses)

    if intent == "system_info":

        operating_system = data.get("operating_system", "Unknown OS")
        os_release = data.get("os_release", "")
        architecture = data.get("architecture", "Unknown architecture")
        processor = data.get("processor", "Unknown processor")
        physical_cores = data.get("cpu_physical_cores")
        logical_cores = data.get("cpu_logical_cores")
        total_ram = data.get("total_ram_gb")

        response = (
            f"Your computer is running {operating_system} "
            f"{os_release}."
        )

        response += f" System architecture is {architecture}."

        if physical_cores is not None and logical_cores is not None:
            response += (
                f" Your processor has {physical_cores} physical cores "
                f"and {logical_cores} logical cores."
            )

        if total_ram is not None:
            response += f" Your system has {total_ram} gigabytes of RAM."

        response += f" Processor details: {processor}."

        return response


def main():

    print("=" * 55)
    print("INTELLIOS RESPONSE GENERATOR TEST")
    print("=" * 55)

    sample_result = {
    "success": True,
    "results": [
        {
            "success": True,
            "intent": "memory_monitor",
            "data": {
                "physical_memory": {
                    "total_gb": 15.7,
                    "used_gb": 11.43,
                    "available_gb": 4.26,
                    "usage_percent": 72.8
                },
                "memory_pressure": {
                    "status": "normal"
                }
            }
        }
    ]
}

    response = generate_response(sample_result)

    print("\nGenerated Response:")
    print(response)

    print("\nResponse generator test completed.")


if __name__ == "__main__":
    main()
