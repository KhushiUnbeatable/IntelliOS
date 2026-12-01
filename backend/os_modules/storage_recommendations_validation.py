"""
Validation for Stage 6 storage recommendations and reports.
"""

import tempfile
from pathlib import Path

from backend.os_modules.storage_recommendations import generate_storage_report


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_storage_recommendations():
    project_root = Path(__file__).resolve().parents[2]
    tests = []

    inventory_report = generate_storage_report()
    tests.append(run_test(
        "Drive-only report",
        inventory_report.get("success") is True
        and inventory_report.get("folder_analysis") is None,
    ))
    tests.append(run_test(
        "Read-only declaration",
        inventory_report.get("read_only") is True,
    ))
    tests.append(run_test(
        "Recommendations structure",
        isinstance(inventory_report.get("recommendations"), list),
    ))

    outside = generate_storage_report(folder_path=r"C:\Windows")
    tests.append(run_test(
        "Outside-root folder is rejected",
        outside.get("success") is True
        and outside.get("folder_analysis") is not None
        and outside["folder_analysis"].get("success") is False,
    ))

    with tempfile.TemporaryDirectory(dir=str(project_root)) as temp_name:
        temp_root = Path(temp_name)
        (temp_root / "nested").mkdir()
        (temp_root / "large.bin").write_bytes(b"A" * 2048)
        (temp_root / "nested" / "duplicate.txt").write_bytes(b"same")
        (temp_root / "nested" / "duplicate-copy.txt").write_bytes(b"same")

        report = generate_storage_report(
            folder_path=str(temp_root),
            large_file_threshold_bytes=1,
            heavy_folder_threshold_bytes=1,
            result_limit=20,
            max_items=1000,
            max_duplicate_files=100,
        )
        tests.append(run_test(
            "Explicit-folder report",
            report.get("success") is True
            and report.get("folder_analysis", {}).get("success") is True,
        ))
        tests.append(run_test(
            "Large-file finding",
            any(item["category"] == "large_file" for item in report["findings"]),
        ))
        tests.append(run_test(
            "Duplicate finding",
            any(item["category"] == "duplicates" for item in report["findings"]),
        ))

    invalid = generate_storage_report(result_limit=101)
    tests.append(run_test(
        "Invalid limit rejection",
        invalid.get("success") is False,
    ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nStorage recommendations validation:")
    print(f"  Total: {len(tests)}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")

    return {
        "success": failed == 0,
        "total_tests": len(tests),
        "passed": passed,
        "failed": failed,
    }


if __name__ == "__main__":
    validate_storage_recommendations()
