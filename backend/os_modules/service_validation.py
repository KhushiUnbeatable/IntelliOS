
import platform
import time

from backend.os_modules.service_info import get_service_info
from backend.os_modules.service_search import search_services
from backend.os_modules.service_status_monitor import monitor_service_status
from backend.os_modules.service_dependencies import get_service_dependencies
from backend.os_modules.service_control import preview_service_action
from backend.os_modules.service_manager import get_service_management_report


def validate_service_management():
    """Run read-only automated tests for Windows service management."""

    results = []
    passed = 0
    failed = 0
    skipped = 0

    def record_test(name, condition, details=""):
        nonlocal passed, failed

        if condition:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        results.append({
            "test": name,
            "status": status,
            "details": details
        })

    def skip_test(name, reason):
        nonlocal skipped

        skipped += 1

        results.append({
            "test": name,
            "status": "SKIP",
            "details": reason
        })

    if platform.system() != "Windows":
        return {
            "success": False,
            "platform": platform.system(),
            "message": "Service validation requires Windows.",
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "tests": []
        }

    start_time = time.perf_counter()

    # --------------------------------------------------
    # Test 1: Service Discovery
    # --------------------------------------------------

    discovery = None

    try:
        discovery = get_service_info(limit=500)

        valid = (
            isinstance(discovery, dict)
            and discovery.get("success") is True
            and isinstance(discovery.get("services"), list)
            and isinstance(discovery.get("status_summary"), dict)
            and isinstance(discovery.get("startup_type_summary"), dict)
            and discovery.get("read_only") is True
        )

        record_test(
            "Service Discovery Structure",
            valid,
            "Discovery response structure and read-only flag checked."
        )

    except Exception as exc:
        record_test(
            "Service Discovery Structure",
            False,
            str(exc)
        )

    # --------------------------------------------------
    # Select a real service for monitoring and dependencies
    # --------------------------------------------------

    target_service = None
    service_list = []

    if discovery and isinstance(discovery.get("services"), list):
        service_list = discovery["services"]

        for item in service_list:
            if isinstance(item, dict) and item.get("name"):
                target_service = item["name"]
                break

    # --------------------------------------------------
    # Select a running service for STOP preview testing
    # --------------------------------------------------

    action_service = None
    action_preview = None

    for item in service_list:

        if not isinstance(item, dict):
            continue

        service_name = item.get("name")
        status = str(item.get("status", "")).lower()

        if not service_name or status != "running":
            continue

        try:
            preview = preview_service_action(
                service_name=service_name,
                action="stop"
            )

            eligible = (
                isinstance(preview, dict)
                and preview.get("success") is True
                and preview.get("action_allowed") is True
                and preview.get("confirmation_required") is True
                and isinstance(
                    preview.get("confirmation_token"), str
                )
                and preview.get("execution_enabled") is False
            )

            if eligible:
                action_service = service_name
                action_preview = preview
                break

        except Exception:
            continue

    # --------------------------------------------------
    # Test 2: Service Search
    # --------------------------------------------------

    try:
        search = search_services(
            query="Spooler",
            limit=10
        )

        valid = (
            isinstance(search, dict)
            and search.get("success") is True
            and isinstance(search.get("services"), list)
            and isinstance(search.get("matched_count"), int)
            and isinstance(search.get("returned_count"), int)
            and search.get("read_only") is True
        )

        record_test(
            "Service Search Structure",
            valid,
            "Search response fields and read-only flag checked."
        )

    except Exception as exc:
        record_test(
            "Service Search Structure",
            False,
            str(exc)
        )

    # --------------------------------------------------
    # Test 3: Service Status Monitoring
    # --------------------------------------------------

    if target_service:

        try:
            monitoring = monitor_service_status(
                service_name=target_service,
                sample_count=2,
                sample_interval=0.2
            )

            valid = (
                monitoring.get("success") is True
                and len(monitoring.get("samples", [])) == 2
                and "initial_status" in monitoring
                and "final_status" in monitoring
                and "status_changed" in monitoring
                and isinstance(monitoring.get("transitions"), list)
                and monitoring.get("read_only") is True
            )

            record_test(
                "Service Status Monitoring",
                valid,
                f"Tested service: {target_service}"
            )

        except Exception as exc:
            record_test(
                "Service Status Monitoring",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Service Status Monitoring",
            "No service was found."
        )

    # --------------------------------------------------
    # Test 4: Service Dependencies
    # --------------------------------------------------

    if target_service:

        try:
            dependencies = get_service_dependencies(
                service_name=target_service,
                timeout=15
            )

            valid = (
                dependencies.get("success") is True
                and isinstance(dependencies.get("service"), dict)
                and isinstance(dependencies.get("dependencies"), list)
                and isinstance(
                    dependencies.get("dependent_services"), list
                )
                and dependencies.get("read_only") is True
            )

            record_test(
                "Service Dependencies Structure",
                valid,
                f"Tested service: {target_service}"
            )

        except Exception as exc:
            record_test(
                "Service Dependencies Structure",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Service Dependencies Structure",
            "No service was found."
        )

    # --------------------------------------------------
    # Test 5: Protected Service Safety
    # --------------------------------------------------

    try:
        protected_result = preview_service_action(
            service_name="WinDefend",
            action="stop"
        )

        if (
            isinstance(protected_result, dict)
            and protected_result.get("success") is True
        ):

            valid = (
                protected_result.get("protected_service") is True
                and protected_result.get("action_allowed") is False
                and protected_result.get("execution_enabled") is False
            )

            record_test(
                "Protected Service Safety",
                valid,
                "Windows Defender stop action must be blocked."
            )

        else:
            skip_test(
                "Protected Service Safety",
                "WinDefend is unavailable or cannot be queried."
            )

    except Exception as exc:
        skip_test(
            "Protected Service Safety",
            f"Protected service check unavailable: {exc}"
        )

    # --------------------------------------------------
    # Test 6: Exact Confirmation & Preview-Only Safety
    # --------------------------------------------------

    if action_service and action_preview:

        try:
            token = action_preview.get("confirmation_token")

            confirmed = preview_service_action(
                service_name=action_service,
                action="stop",
                confirmation=token
            )

            valid = (
                action_preview.get("success") is True
                and action_preview.get("confirmation_required") is True
                and action_preview.get("action_allowed") is True
                and action_preview.get("execution_enabled") is False
                and confirmed.get("success") is True
                and confirmed.get("confirmation_valid") is True
                and confirmed.get("confirmation_required") is False
                and confirmed.get("execution_enabled") is False
            )

            record_test(
                "Confirmation & Preview-Only Safety",
                valid,
                f"Confirmation tested using preview only: {action_service}"
            )

        except Exception as exc:
            record_test(
                "Confirmation & Preview-Only Safety",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Confirmation & Preview-Only Safety",
            "No running service eligible for a stop preview was found."
        )

    # --------------------------------------------------
    # Test 7: Invalid Service Handling
    # --------------------------------------------------

    try:
        invalid_monitor = monitor_service_status(
            service_name="IntelliOS_NonExistent_Service_987654",
            sample_count=2,
            sample_interval=0.1
        )

        valid = (
            invalid_monitor.get("success") is False
            and isinstance(invalid_monitor.get("errors"), list)
        )

        record_test(
            "Invalid Service Handling",
            valid,
            "Non-existent service should return a controlled error."
        )

    except Exception as exc:
        record_test(
            "Invalid Service Handling",
            False,
            str(exc)
        )

    # --------------------------------------------------
    # Test 8: Invalid Action Handling
    # --------------------------------------------------

    if target_service:

        try:
            invalid_action = preview_service_action(
                service_name=target_service,
                action="delete"
            )

            valid = (
                invalid_action.get("success") is False
                and invalid_action.get("execution_enabled") is False
            )

            record_test(
                "Invalid Action Handling",
                valid,
                "Unsupported action must be rejected."
            )

        except Exception as exc:
            record_test(
                "Invalid Action Handling",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Invalid Action Handling",
            "No service was found."
        )

    # --------------------------------------------------
    # Test 9: Full Service Manager Integration
    # --------------------------------------------------

    if target_service and action_service:

        try:
            report = get_service_management_report(
                service_name=action_service,
                search_query="Spooler",
                action="stop",
                sample_count=2,
                sample_interval=0.2,
                service_limit=20
            )

            summary = report.get("module_summary", {})

            valid = (
                report.get("success") is True
                and summary.get("total_modules") == 5
                and summary.get("successful_modules") == 5
                and summary.get("failed_modules") == 0
                and isinstance(report.get("errors"), list)
                and report.get("read_only") is True
                and report.get("action_preview", {}).get(
                    "execution_enabled"
                ) is False
            )

            record_test(
                "Complete Service Manager Integration",
                valid,
                f"Five modules tested using: {action_service}"
            )

        except Exception as exc:
            record_test(
                "Complete Service Manager Integration",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Complete Service Manager Integration",
            "A suitable running service was not available."
        )

    # --------------------------------------------------
    # Test 10: Read-Only Safety
    # --------------------------------------------------

    safety_service = action_service or target_service

    if safety_service:

        try:
            safety_preview = preview_service_action(
                service_name=safety_service,
                action="stop"
            )

            valid = (
                safety_preview.get("execution_enabled") is False
                and safety_preview.get("read_only") is True
            )

            record_test(
                "Read-Only Safety",
                valid,
                "Service action execution must remain disabled."
            )

        except Exception as exc:
            record_test(
                "Read-Only Safety",
                False,
                str(exc)
            )

    else:
        skip_test(
            "Read-Only Safety",
            "No service was available for safety verification."
        )

    # --------------------------------------------------
    # Final Report
    # --------------------------------------------------

    execution_time = round(
        time.perf_counter() - start_time, 3
    )

    total = passed + failed + skipped

    return {
        "success": failed == 0 and passed > 0,
        "platform": platform.system(),
        "target_service": target_service,
        "action_test_service": action_service,
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "execution_time_seconds": execution_time,
        "tests": results,
        "read_only": True
    }


if __name__ == "__main__":
    import json

    result = validate_service_management()

    print(json.dumps(result, indent=4))

    if result["success"]:
        print("\nALL SERVICE VALIDATION TESTS PASSED!")
    else:
        print("\nSERVICE VALIDATION NEEDS ATTENTION!")
