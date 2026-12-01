"""
Validation for the Phase 10 Stage 2 storage inventory.
"""

from backend.os_modules.storage_inventory import get_storage_inventory


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_storage_inventory():
    result = get_storage_inventory()
    tests = []

    tests.append(run_test(
        "Live inventory response",
        isinstance(result, dict),
        "Storage inventory must return a dictionary."
    ))
    tests.append(run_test(
        "Read-only declaration",
        result.get("read_only") is True,
        "Inventory must declare read-only behavior."
    ))
    tests.append(run_test(
        "Drive data available",
        result.get("success") is True and isinstance(result.get("drives"), list),
        f"Detected {result.get('drive_count', 0)} accessible drive(s)."
    ))

    if result.get("success"):
        for drive in result["drives"]:
            required = (
                "name", "device", "mountpoint", "filesystem",
                "total_bytes", "used_bytes", "free_bytes",
                "usage_percent"
            )
            tests.append(run_test(
                f"Drive fields: {drive.get('mountpoint', 'unknown')}",
                all(field in drive for field in required),
                "Required live capacity fields were checked."
            ))
            tests.append(run_test(
                f"Capacity math: {drive.get('mountpoint', 'unknown')}",
                (
                    0 <= drive["usage_percent"] <= 100
                    and drive["used_bytes"] <= drive["total_bytes"]
                    and drive["free_bytes"] <= drive["total_bytes"]
                ),
                "Usage and byte values must remain within valid bounds."
            ))

        summary = result.get("summary", {})
        tests.append(run_test(
            "Inventory summary",
            isinstance(summary, dict)
            and 0 <= summary.get("usage_percent", -1) <= 100
            and isinstance(summary.get("drive_with_most_free"), str),
            "Summary must contain aggregate capacity and drive ranking."
        ))

    passed = sum(tests)
    failed = len(tests) - passed

    print("\nStorage inventory validation:")
    print(f"  Total: {len(tests)}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")

    return {
        "success": failed == 0,
        "total_tests": len(tests),
        "passed": passed,
        "failed": failed,
        "inventory_success": result.get("success"),
    }


if __name__ == "__main__":
    validate_storage_inventory()
