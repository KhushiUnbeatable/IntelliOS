
import time
import io
from contextlib import redirect_stdout

from backend.os_modules.system_monitor import get_complete_system_info


def validate_monitoring():

    print("\n===== INTELLIOS VALIDATION TEST =====")

    start_time = time.perf_counter()

    # Suppress normal monitoring output during validation
    with redirect_stdout(io.StringIO()):
        data = get_complete_system_info()

    execution_time = round(
        time.perf_counter() - start_time, 3
    )

    expected_modules = [
        "system",
        "cpu",
        "memory",
        "disks",
        "networks",
        "processes"
    ]

    print("\n--- MODULE VALIDATION ---")

    for module in expected_modules:
        if module in data:
            print(module, ": PASS")
        else:
            print(module, ": FAIL")

    print("\n--- DATA TYPE VALIDATION ---")

    expected_types = {
        "system": dict,
        "cpu": dict,
        "memory": dict,
        "disks": list,
        "networks": list,
        "processes": list
    }

    for module, expected_type in expected_types.items():

        if isinstance(data.get(module), expected_type):
            print(module, ": PASS")
        else:
            print(module, ": FAIL")

    print("\n--- BASIC DATA VALIDATION ---")

    checks = {
        "CPU percentage": (
            0 <= data["cpu"]["overall_usage_percent"] <= 100
        ),
        "RAM percentage": (
            0 <= data["memory"]["usage_percent"] <= 100
        ),
        "Total RAM positive": (
            data["memory"]["total_ram_gb"] > 0
        ),
        "Disk data available": (
            len(data["disks"]) > 0
        ),
        "Network interfaces detected": (
            len(data["networks"]) > 0
        ),
        "Process data available": (
            len(data["processes"]) > 0
        )
    }

    for name, result in checks.items():
        print(name, ":", "PASS" if result else "FAIL")

    all_passed = (
        all(
            module in data
            and isinstance(data[module], expected_type)
            for module, expected_type in expected_types.items()
        )
        and all(checks.values())
    )

    print("\n--- PERFORMANCE ---")
    print("Execution Time:", execution_time, "seconds")

    print("\n===== FINAL RESULT =====")

    if all_passed:
        print("ALL VALIDATION TESTS PASSED")
    else:
        print("SOME VALIDATION TESTS FAILED")

    return all_passed


if __name__ == "__main__":
    validate_monitoring()
