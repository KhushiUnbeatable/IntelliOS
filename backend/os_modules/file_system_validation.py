
from pathlib import Path

from backend.os_modules.file_system_manager import (
    get_file_system_management_report
)


def run_test(test_name, condition):
    status = "PASS" if condition else "FAIL"
    print(f"{test_name}: {status}")
    return condition


def validate_file_system():

    project_folder = Path(__file__).resolve().parents[2]

    print("\n========== INTELLIOS FILE SYSTEM VALIDATION ==========\n")

    results = []

    # Test 1: Valid directory integration
    report = get_file_system_management_report(
        folder_path=project_folder,
        search_extension=".py",
        search_limit=10,
        top_extensions=5,
        junk_result_limit=20
    )

    results.append(
        run_test(
            "Valid Directory Integration",
            report.get("success") is True
        )
    )

    # Test 2: All six modules executed successfully
    results.append(
        run_test(
            "All Six Modules Successful",
            report.get("successful_sections") == 6
            and report.get("failed_sections") == []
        )
    )

    # Test 3: Report structure
    required_sections = [
        "file_system_info",
        "folder_size_analysis",
        "file_search",
        "extension_analysis",
        "duplicate_detection",
        "junk_detection"
    ]

    results.append(
        run_test(
            "Report Structure",
            all(section in report for section in required_sections)
        )
    )

    # Test 4: Invalid directory
    invalid_report = get_file_system_management_report(
        folder_path=project_folder / "THIS_FOLDER_DOES_NOT_EXIST"
    )

    results.append(
        run_test(
            "Invalid Directory Handling",
            invalid_report.get("success") is False
        )
    )

    # Test 5: File path instead of directory
    file_path_report = get_file_system_management_report(
        folder_path=Path(__file__).resolve()
    )

    results.append(
        run_test(
            "File Instead Of Directory Handling",
            file_path_report.get("success") is False
        )
    )

    # Test 6: Read-only safety declaration
    results.append(
        run_test(
            "Read-Only Safety Declaration",
            "No files or folders were modified"
            in report.get("action_taken", "")
        )
    )

    passed = sum(results)
    failed = len(results) - passed

    print("\n========== VALIDATION SUMMARY ==========")
    print("Total Tests:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)

    if failed == 0:
        print("\nALL FILE SYSTEM VALIDATION TESTS PASSED!")
    else:
        print("\nSOME VALIDATION TESTS FAILED.")

    return {
        "total_tests": len(results),
        "passed": passed,
        "failed": failed,
        "success": failed == 0
    }


if __name__ == "__main__":
    validate_file_system()
