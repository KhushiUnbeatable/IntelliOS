"""
Validation for bounded Phase 10 Stage 4 rankings.
"""

from pathlib import Path
import os
import tempfile

from backend.os_modules.file_ranking_analysis import analyze_file_ranking
from backend.os_modules.duplicate_detection import detect_duplicate_files


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_file_ranking():
    project_root = Path(__file__).resolve().parents[2]
    tests = []

    outside = analyze_file_ranking(
        str(Path.home()),
        allowed_roots=[project_root],
    )
    tests.append(run_test("Rejects outside root", outside.get("success") is False))

    result = analyze_file_ranking(
        str(project_root),
        allowed_roots=[project_root],
        result_limit=10,
        max_items=1000,
    )
    tests.append(run_test("Ranking response", result.get("success") is True))
    tests.append(run_test(
        "Ranking structure",
        isinstance(result.get("largest_files"), list)
        and isinstance(result.get("largest_folders"), list)
        and isinstance(result.get("empty_files"), list),
    ))
    tests.append(run_test("Read-only declaration", result.get("read_only") is True))

    duplicates = detect_duplicate_files(str(project_root), max_files=1000)
    tests.append(run_test(
        "Bounded duplicate scan",
        duplicates.get("success") is True
        and duplicates.get("max_files") == 1000,
    ))

    direct_outside = detect_duplicate_files(
        str(Path.home()),
        max_files=100,
        allowed_roots=[project_root],
    )
    tests.append(run_test(
        "Duplicate direct call rejects outside root",
        direct_outside.get("success") is False,
        "Direct module calls must enforce allowed roots.",
    ))

    application_data = Path.home() / "Application Data"
    junction = detect_duplicate_files(
        str(application_data),
        max_files=100,
        allowed_roots=[Path.home()],
    )
    tests.append(run_test(
        "Windows junction direct call is skipped",
        junction.get("success") is False,
        "A junction/reparse point must not be treated as a normal folder.",
    ))

    with tempfile.TemporaryDirectory(dir=str(project_root)) as temp_name:
        temp_root = Path(temp_name)
        (temp_root / "sub").mkdir()
        (temp_root / "sub" / "deep").mkdir()
        (temp_root / "a.txt").write_bytes(b"A" * 100)
        (temp_root / "sub" / "b.txt").write_bytes(b"B" * 50)
        (temp_root / "sub" / "deep" / "c.txt").write_bytes(b"C" * 25)

        ranking = analyze_file_ranking(
            str(temp_root),
            allowed_roots=[project_root],
            result_limit=20,
            max_items=1000,
        )
        folders = {
            Path(item["path"]).name: item["size_bytes"]
            for item in ranking.get("largest_folders", [])
        }
        tests.append(run_test(
            "Nested folder sizes are not double-counted",
            folders.get("sub") == 75
            and folders.get("deep") == 25,
        ))

        byte_limited = detect_duplicate_files(
            str(temp_root),
            max_files=100,
            allowed_roots=[project_root],
            max_total_bytes=10,
            max_execution_seconds=30,
        )
        tests.append(run_test(
            "Duplicate byte-budget exhaustion is reported",
            byte_limited.get("success") is True
            and "total_bytes" in byte_limited.get("stopped_reasons", [])
            and byte_limited.get("completed") is False,
        ))

        time_limited = detect_duplicate_files(
            str(temp_root),
            max_files=100,
            allowed_roots=[project_root],
            max_total_bytes=1024,
            max_execution_seconds=0.001,
        )
        tests.append(run_test(
            "Duplicate execution-budget exhaustion is reported",
            time_limited.get("success") is True
            and "execution_time" in time_limited.get("stopped_reasons", [])
            and time_limited.get("completed") is False,
        ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nFile ranking validation:")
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
    validate_file_ranking()
