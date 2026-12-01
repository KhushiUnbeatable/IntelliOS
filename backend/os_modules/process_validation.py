
import os
import time

import psutil

from backend.os_modules.process_manager import (
    get_process_overview,
    find_processes,
    get_process_hierarchy,
    get_process_resource_report,
    get_top_resource_consumers,
    suspend_managed_process,
    resume_managed_process,
    preview_process_termination,
    get_process_management_report
)


def validate_process_management():

    start_time = time.perf_counter()

    results = []

    current_pid = os.getpid()

    def run_test(test_name, test_function):

        try:
            passed = test_function()

            if passed:
                results.append({
                    "test": test_name,
                    "status": "PASS"
                })
            else:
                results.append({
                    "test": test_name,
                    "status": "FAIL",
                    "message": "Validation condition not satisfied."
                })

        except Exception as error:

            results.append({
                "test": test_name,
                "status": "FAIL",
                "message": str(error)
            })

    # Test 1: Process Details
    def test_process_details():

        data = get_process_overview(current_pid)

        return (
            isinstance(data, dict)
            and data.get("pid") == current_pid
            and data.get("name") is not None
            and data.get("status") is not None
        )

    # Test 2: Process Search
    def test_process_search():

        data = find_processes(str(current_pid))

        return (
            isinstance(data, dict)
            and data.get("count", 0) >= 1
            and any(
                item.get("pid") == current_pid
                for item in data.get("results", [])
            )
        )

    # Test 3: Process Hierarchy
    def test_process_hierarchy():

        data = get_process_hierarchy(current_pid)

        return (
            isinstance(data, dict)
            and data.get("process", {}).get("pid") == current_pid
            and isinstance(data.get("children"), list)
            and isinstance(data.get("tree"), dict)
            and "total_descendant_count" in data
        )

    # Test 4: Process Resource Usage
    def test_resource_usage():

        data = get_process_resource_report(
            current_pid,
            sample_interval=0.2
        )

        return (
            isinstance(data, dict)
            and data.get("pid") == current_pid
            and isinstance(data.get("cpu_percent"), (int, float))
            and data["cpu_percent"] >= 0
            and isinstance(data.get("memory_rss_mb"), (int, float))
            and data["memory_rss_mb"] >= 0
            and isinstance(data.get("memory_percent"), (int, float))
            and data["memory_percent"] >= 0
        )

    # Test 5: Top CPU and Memory Processes
    def test_top_resource_consumers():

        data = get_top_resource_consumers(
            limit=3,
            sample_interval=0.2
        )

        cpu_data = data.get("top_cpu_processes", {})
        memory_data = data.get("top_memory_processes", {})

        return (
            isinstance(data, dict)
            and isinstance(data.get("logical_cpu_count"), int)
            and data["logical_cpu_count"] > 0
            and isinstance(cpu_data.get("top_processes"), list)
            and isinstance(memory_data.get("top_processes"), list)
            and len(cpu_data["top_processes"]) <= 3
            and len(memory_data["top_processes"]) <= 3
        )

    # Test 6: Suspend Confirmation Protection
    def test_suspend_safety():

        result = suspend_managed_process(current_pid)

        return (
            isinstance(result, dict)
            and result.get("success") is False
            and "confirmation" in result.get("message", "").lower()
        )

    # Test 7: Resume Confirmation Protection
    def test_resume_safety():

        result = resume_managed_process(current_pid)

        return (
            isinstance(result, dict)
            and result.get("success") is False
            and "confirmation" in result.get("message", "").lower()
        )

    # Test 8: Termination Self Protection
    def test_termination_safety():

        result = preview_process_termination(current_pid)

        return (
            isinstance(result, dict)
            and result.get("success") is False
            and "cannot control its own process"
            in result.get("message", "").lower()
        )

    # Test 9: Combined Process Management Report
    def test_combined_report():

        data = get_process_management_report(
            current_pid,
            limit=3
        )

        required_sections = [
            "process_details",
            "process_hierarchy",
            "resource_usage",
            "top_resource_consumers"
        ]

        return (
            isinstance(data, dict)
            and all(section in data for section in required_sections)
            and data["process_details"].get("pid") == current_pid
            and data["process_hierarchy"].get("process", {}).get("pid")
            == current_pid
        )

    print("\n===== INTELLIOS PROCESS VALIDATION =====")

    tests = [
        ("Process Details", test_process_details),
        ("Process Search", test_process_search),
        ("Process Hierarchy", test_process_hierarchy),
        ("Resource Usage", test_resource_usage),
        ("Top CPU and Memory Processes", test_top_resource_consumers),
        ("Suspend Safety", test_suspend_safety),
        ("Resume Safety", test_resume_safety),
        ("Termination Safety", test_termination_safety),
        ("Combined Process Report", test_combined_report)
    ]

    for test_name, test_function in tests:

        run_test(test_name, test_function)

    print("\n===== VALIDATION RESULTS =====")

    for result in results:

        print(
            f"{result['test']}: {result['status']}"
        )

        if "message" in result:
            print("Reason:", result["message"])

    passed = sum(
        result["status"] == "PASS"
        for result in results
    )

    failed = sum(
        result["status"] == "FAIL"
        for result in results
    )

    execution_time = time.perf_counter() - start_time

    print("\n===== FINAL SUMMARY =====")

    print("Total Tests:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Execution Time:", round(execution_time, 3), "seconds")

    if failed == 0:
        print("\nALL PROCESS VALIDATION TESTS PASSED!")
    else:
        print("\nSOME VALIDATION TESTS FAILED!")

    return {
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "execution_time": round(execution_time, 3),
        "results": results
    }


if __name__ == "__main__":

    validate_process_management()
