"""
Validation for bounded Phase 10 folder metadata analysis.
"""

from pathlib import Path

from backend.os_modules.folder_metadata_analysis import analyze_folder_metadata


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_folder_metadata():
    project_root = Path(__file__).resolve().parents[2]
    tests = []

    invalid = analyze_folder_metadata(
        "",
        allowed_roots=[project_root],
    )
    tests.append(run_test(
        "Rejects empty path",
        invalid.get("success") is False,
    ))

    outside = analyze_folder_metadata(
        str(Path.home()),
        allowed_roots=[project_root],
    )
    tests.append(run_test(
        "Rejects outside allowed roots",
        outside.get("success") is False,
    ))

    result = analyze_folder_metadata(
        str(project_root),
        allowed_roots=[project_root],
        max_depth=2,
        max_items=500,
    )
    tests.append(run_test(
        "Live metadata response",
        result.get("success") is True,
        f"Processed {result.get('processed_items', 0)} bounded items.",
    ))
    tests.append(run_test(
        "Read-only declaration",
        result.get("read_only") is True,
    ))
    tests.append(run_test(
        "Metadata structure",
        isinstance(result.get("counts"), dict)
        and isinstance(result.get("file_categories"), dict)
        and isinstance(result.get("extensions"), list),
    ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nFolder metadata validation:")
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
    validate_folder_metadata()
