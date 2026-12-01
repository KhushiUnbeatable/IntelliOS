
import os
import time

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

from backend.os_modules.memory_manager import (
    get_memory_management_report
)


def run_memory_validation():
    """
    Run automated validation tests for IntelliOS
    Memory Management modules.
    """

    results = []

    def run_test(test_name, test_function):
        start_time = time.perf_counter()

        try:
            passed = test_function()

            results.append({
                "test": test_name,
                "status": "PASS" if passed else "FAIL",
                "execution_time_seconds": round(
                    time.perf_counter() - start_time, 4
                )
            })

        except Exception as error:
            results.append({
                "test": test_name,
                "status": "FAIL",
                "error": str(error),
                "execution_time_seconds": round(
                    time.perf_counter() - start_time, 4
                )
            })

    # Test 1: Overall memory analysis
    def test_memory_analysis():
        result = get_memory_analysis()

        if not isinstance(result, dict):
            return False

        if result.get("success") is not True:
            return False

        physical = result.get("physical_memory", {})
        virtual = result.get("virtual_memory", {})
        pressure = result.get("memory_pressure", {})

        return (
            physical.get("total_gb", 0) > 0
            and 0 <= physical.get("usage_percent", -1) <= 100
            and virtual.get("total_gb", 0) >= 0
            and pressure.get("status") in [
                "normal", "moderate", "high", "critical"
            ]
        )

    # Test 2: Repeated memory monitoring
    def test_memory_monitoring():
        result = monitor_memory(
            sample_count=2,
            interval=0.1,
            high_usage_threshold=80
        )

        if result.get("success") is not True:
            return False

        samples = result.get("samples", [])
        summary = result.get("summary", {})

        return (
            len(samples) == 2
            and all(
                0 <= sample.get("usage_percent", -1) <= 100
                for sample in samples
            )
            and summary.get("memory_trend") in [
                "stable", "increasing", "decreasing"
            ]
            and 0 <= summary.get(
                "average_usage_percent", -1
            ) <= 100
        )

    # Test 3: Specific process memory information
    def test_process_memory():
        result = get_process_memory_usage(os.getpid())

        return (
            result.get("success") is True
            and result.get("pid") == os.getpid()
            and result.get("name") is not None
            and result.get("rss_mb", -1) >= 0
            and result.get("vms_mb", -1) >= 0
            and 0 <= result.get("memory_percent", -1) <= 100
        )

    # Test 4: Top memory process ranking
    def test_top_memory_processes():
        result = get_top_memory_processes(limit=5)

        if result.get("success") is not True:
            return False

        processes = result.get("top_processes", [])

        if len(processes) > 5:
            return False

        memory_values = [
            process["rss_mb"] for process in processes
        ]

        return (
            result.get("returned_processes") == len(processes)
            and memory_values == sorted(
                memory_values, reverse=True
            )
            and all(value >= 0 for value in memory_values)
        )

    # Test 5: Invalid PID handling
    def test_invalid_pid():
        result = get_process_memory_usage(0)

        return (
            result.get("success") is False
            and "error" in result
        )

    # Test 6: Invalid input handling
    def test_invalid_configuration():
        invalid_limit = get_top_memory_processes(limit=0)

        invalid_report = get_memory_management_report(
            sample_count=1
        )

        return (
            invalid_limit.get("success") is False
            and invalid_report.get("success") is False
        )

    # Test 7: Complete memory integration
    def test_complete_memory_report():
        result = get_memory_management_report(
            pid=os.getpid(),
            top_limit=3,
            sample_count=2,
            interval=0.1,
            high_usage_threshold=80
        )

        if result.get("success") is not True:
            return False

        return (
            result.get("memory_analysis", {}).get("success")
            is True
            and result.get("memory_monitoring", {}).get("success")
            is True
            and result.get("top_memory_processes", {}).get("success")
            is True
            and result.get("specific_process", {}).get("success")
            is True
            and result.get("specific_process", {}).get("pid")
            == os.getpid()
        )

    # Execute all tests
    run_test("Memory Analysis", test_memory_analysis)

    run_test("Memory Monitoring", test_memory_monitoring)

    run_test("Specific Process Memory", test_process_memory)

    run_test("Top Memory Process Ranking", test_top_memory_processes)

    run_test("Invalid PID Handling", test_invalid_pid)

    run_test("Invalid Configuration Handling", test_invalid_configuration)

    run_test("Complete Memory Integration", test_complete_memory_report)

    # Calculate final results
    total_tests = len(results)

    passed_tests = sum(
        1 for result in results
        if result["status"] == "PASS"
    )

    failed_tests = total_tests - passed_tests

    return {
        "success": failed_tests == 0,
        "results": results,
        "summary": {
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests
        }
    }


if __name__ == "__main__":

    start_time = time.perf_counter()

    report = run_memory_validation()

    print("\n========== INTELLIOS MEMORY VALIDATION ==========\n")

    for result in report["results"]:
        print(
            f'{result["test"]}: {result["status"]}'
        )

        if "error" in result:
            print("Error:", result["error"])

    print("\n--------------- SUMMARY ---------------")

    print("Total Tests:", report["summary"]["total_tests"])
    print("Passed:", report["summary"]["passed"])
    print("Failed:", report["summary"]["failed"])

    execution_time = time.perf_counter() - start_time

    print(
        "Execution Time:",
        round(execution_time, 3),
        "seconds"
    )

    if report["success"]:
        print("\nALL MEMORY VALIDATION TESTS PASSED!")
    else:
        print("\nSOME MEMORY VALIDATION TESTS FAILED!")
