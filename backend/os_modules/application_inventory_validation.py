"""
Validation for Stage 5 installed application and game inventory.
"""

from pathlib import Path

from backend.os_modules.application_inventory import (
    get_installed_applications,
    is_detectable_game,
)


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_application_inventory():
    tests = []

    invalid_limit = get_installed_applications(limit=0)
    tests.append(run_test(
        "Rejects invalid limit",
        invalid_limit.get("success") is False,
    ))

    invalid_games = get_installed_applications(include_games="yes")
    tests.append(run_test(
        "Rejects invalid include_games",
        invalid_games.get("success") is False,
    ))

    result = get_installed_applications(limit=100)
    tests.append(run_test(
        "Live inventory response",
        result.get("success") is True,
    ))
    tests.append(run_test(
        "Read-only declaration",
        result.get("read_only") is True,
    ))
    tests.append(run_test(
        "Application and game lists",
        isinstance(result.get("applications"), list)
        and isinstance(result.get("games"), list),
    ))
    tests.append(run_test(
        "No invented sizes",
        all(
            (item.get("size_bytes") is not None and item.get("size_source"))
            or (item.get("size_bytes") is None and item.get("size_source") is None)
            for item in result.get("applications", [])
        ),
    ))
    tests.append(run_test(
        "Conservative game detection",
        is_detectable_game("Minecraft", "Mojang") is True
        and is_detectable_game("Riot Vanguard", "Riot Games") is False
        and is_detectable_game("SteamTools") is False,
    ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nApplication inventory validation:")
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
    validate_application_inventory()
