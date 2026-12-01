
import platform
import time
import psutil


# Critical Windows and security services.
# These services are blocked from management previews.
PROTECTED_SERVICES = {
    "rpcss",
    "dcomlaunch",
    "plugplay",
    "power",
    "eventlog",
    "wininit",
    "lsass",
    "samss",
    "services",
    "winlogon",
    "cryptsvc",
    "windefend",
    "mdcoresvc",
    "mpssvc",
    "bfe",
    "securityhealthservice",
    "wscsvc",
    "nlasvc",
    "netprofm",
    "dhcp",
    "dnscache",
    "lanmanworkstation",
    "lanmanserver",
}


def preview_service_action(
    service_name,
    action,
    confirmation=None
):
    """
    Generate a safe preview for a Windows service action.

    Supported actions:
        start
        stop

    IMPORTANT:
    This function NEVER starts, stops, or modifies a service.
    It only validates and generates an action preview.
    """

    start_time = time.perf_counter()

    result = {
        "success": False,
        "platform": platform.system(),
        "service_name": service_name,
        "requested_action": action,
        "current_status": None,
        "current_start_type": None,
        "service_pid": None,
        "protected_service": False,
        "confirmation_required": True,
        "confirmation_token": None,
        "confirmation_valid": False,
        "action_allowed": False,
        "execution_enabled": False,
        "dependency_check_required": False,
        "warnings": [],
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    try:
        # Platform validation
        if platform.system() != "Windows":
            result["errors"].append(
                "Service management preview is supported only on Windows."
            )
            return result

        # Service name validation
        if (
            not isinstance(service_name, str)
            or not service_name.strip()
        ):
            result["errors"].append(
                "service_name must be a non-empty string."
            )
            return result

        service_name = service_name.strip()
        result["service_name"] = service_name

        # Action validation
        if not isinstance(action, str):
            result["errors"].append(
                "action must be either 'start' or 'stop'."
            )
            return result

        action = action.strip().lower()
        result["requested_action"] = action

        if action not in {"start", "stop"}:
            result["errors"].append(
                "Unsupported action. Use 'start' or 'stop'."
            )
            return result

        # Retrieve actual service information
        service = psutil.win_service_get(service_name)
        service_info = service.as_dict()

        canonical_name = service_info.get("name")

        if not canonical_name:
            result["errors"].append(
                "Could not verify the exact Windows service name."
            )
            return result

        result["service_name"] = canonical_name

        current_status = service_info.get("status")
        start_type = service_info.get("start_type")
        pid = service_info.get("pid")

        result["current_status"] = current_status
        result["current_start_type"] = start_type
        result["service_pid"] = pid

        # Critical service protection
        if canonical_name.casefold() in PROTECTED_SERVICES:
            result["protected_service"] = True
            result["warnings"].append(
                "This is a protected Windows service. "
                "Management is blocked."
            )
            return result

        # Check whether the requested action is meaningful
        if action == "start":
            if current_status == "running":
                result["warnings"].append(
                    "Service is already running. No start action is needed."
                )
                return result

            if start_type == "disabled":
                result["warnings"].append(
                    "Service startup type is disabled. "
                    "It must not be enabled automatically."
                )
                return result

        if action == "stop":
            if current_status == "stopped":
                result["warnings"].append(
                    "Service is already stopped. No stop action is needed."
                )
                return result

            result["dependency_check_required"] = True
            result["warnings"].append(
                "Dependent services must be checked before any stop operation."
            )

        # Generate exact confirmation token
        expected_token = f"{action.upper()} {canonical_name}"

        result["confirmation_token"] = expected_token

        result["confirmation_valid"] = (
            isinstance(confirmation, str)
            and confirmation == expected_token
        )

        result["confirmation_required"] = (
            not result["confirmation_valid"]
        )

        result["action_allowed"] = True

        if not result["confirmation_valid"]:
            result["warnings"].append(
                "Exact confirmation is required before this action "
                "can be considered for a future execution module."
            )

        # This module is deliberately preview-only.
        result["execution_enabled"] = False

        result["success"] = True

    except psutil.NoSuchProcess:
        result["errors"].append(
            "The specified Windows service does not exist."
        )

    except psutil.AccessDenied:
        result["errors"].append(
            "Access denied while reading service information."
        )

    except Exception as exc:
        result["errors"].append(
            f"{type(exc).__name__}: {exc}"
        )

    finally:
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )

    return result
