
"""
IntelliOS - Safety & Permission Manager

Responsibilities:
1. Classify command risk.
2. Check whether an intent is permitted.
3. Validate confirmation tokens when required.
4. Maintain an in-memory audit log.

IMPORTANT:
This module does not execute OS operations.
Destructive actions remain blocked.
"""

from datetime import datetime, timezone


# Only these read-only intents are currently permitted.
ALLOWED_INTENTS = {
    "system_info",
    "cpu_monitor",
    "memory_monitor",
    "disk_monitor",
    "network_monitor",
    "process_resource_monitor",
    "process_inspection",
    "storage_overview",
    "storage_applications",
    "storage_games",
    "largest_files",
    "largest_folders",
    "duplicate_files",
    "storage_recommendations",
    "file_locator",
}

# These actions must never be executed by the current system.
BLOCKED_INTENTS = {
    "process_termination",
    "terminate_process",
    "service_control",
    "stop_service",
    "start_service",
    "file_deletion",
    "delete_file",
    "file_modification",
    "system_modification",
    "registry_modification",
    "shutdown",
    "restart",
}

# Risk levels for known intent categories.
RISK_LEVELS = {
    "system_info": "low",
    "cpu_monitor": "low",
    "memory_monitor": "low",
    "disk_monitor": "low",
    "network_monitor": "low",
    "process_manager": "medium",
    "file_system": "medium",
    "storage_manager": "medium",
    "service_manager": "high",
    "process_termination": "high",
    "terminate_process": "high",
    "service_control": "high",
    "stop_service": "high",
    "start_service": "high",
    "file_deletion": "high",
    "delete_file": "high",
    "file_modification": "high",
    "system_modification": "high",
    "registry_modification": "high",
    "shutdown": "high",
    "restart": "high",
    "process_resource_monitor": "low",
    "process_inspection": "low",
    "storage_overview": "low",
    "storage_applications": "low",
    "storage_games": "low",
    "largest_files": "low",
    "largest_folders": "low",
    "duplicate_files": "low",
    "storage_recommendations": "low",
    "file_locator": "low",
}

# Confirmation is required for medium and high-risk actions.
CONFIRMATION_REQUIRED_LEVELS = {"medium", "high"}

# In-memory audit log. It is not written to disk.
_AUDIT_LOG = []


def get_risk_level(intent):
    """
    Return the risk level associated with an intent.
    Unknown intents are classified as high risk.
    """
    if not isinstance(intent, str) or not intent.strip():
        return "high"

    return RISK_LEVELS.get(intent.strip().lower(), "high")


def is_intent_allowed(intent):
    """
    Check whether an intent belongs to the current allowlist.
    """
    if not isinstance(intent, str):
        return False

    normalized_intent = intent.strip().lower()

    if normalized_intent in BLOCKED_INTENTS:
        return False

    return normalized_intent in ALLOWED_INTENTS


def is_confirmation_required(intent):
    """
    Check whether an intent requires user confirmation.
    """
    risk_level = get_risk_level(intent)

    return risk_level in CONFIRMATION_REQUIRED_LEVELS


def validate_confirmation(intent, confirmation=None):
    """
    Validate the confirmation token for an intent.

    This only validates a token. It does not authorize
    destructive operations or execute anything.
    """
    if not is_confirmation_required(intent):
        return {
            "required": False,
            "provided": confirmation is not None,
            "valid": True,
            "message": "Confirmation is not required.",
        }

    expected_token = f"CONFIRM {intent.strip().upper()}"
    is_valid = (
        isinstance(confirmation, str)
        and confirmation.strip() == expected_token
    )

    return {
        "required": True,
        "provided": confirmation is not None,
        "valid": is_valid,
        "message": (
            "Confirmation token accepted."
            if is_valid
            else "Valid confirmation token required."
        ),
    }


def record_audit_event(
    intent,
    allowed,
    risk_level,
    reason,
    command=None,
):
    """
    Record a safety decision in the in-memory audit log.
    """
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "intent": intent,
        "command": command,
        "allowed": bool(allowed),
        "risk_level": risk_level,
        "reason": reason,
    }

    _AUDIT_LOG.append(event)

    return event.copy()


def get_audit_log(limit=100):
    """
    Return the latest audit events.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        return {
            "success": False,
            "error": "limit must be a positive integer.",
            "events": [],
        }

    events = _AUDIT_LOG[-limit:]

    return {
        "success": True,
        "total_events": len(_AUDIT_LOG),
        "returned_events": len(events),
        "events": [event.copy() for event in events],
    }


def clear_audit_log():
    """
    Clear the in-memory audit log.
    This does not modify any OS files or settings.
    """
    previous_count = len(_AUDIT_LOG)
    _AUDIT_LOG.clear()

    return {
        "success": True,
        "cleared_events": previous_count,
    }


def check_permission(intent, confirmation=None, command=None):
    """
    Evaluate whether an intent is permitted.

    This function only makes a permission decision.
    It never executes an OS function.
    """
    if not isinstance(intent, str) or not intent.strip():
        result = {
            "success": False,
            "intent": intent,
            "allowed": False,
            "risk_level": "high",
            "confirmation_required": False,
            "confirmation_valid": False,
            "execution_enabled": False,
            "reason": "Invalid or empty intent.",
        }

        record_audit_event(
            intent, False, "high", result["reason"], command
        )
        return result

    normalized_intent = intent.strip().lower()
    risk_level = get_risk_level(normalized_intent)

    # Explicitly blocked actions are rejected first.
    if normalized_intent in BLOCKED_INTENTS:
        reason = "This action is blocked by IntelliOS safety policy."

        record_audit_event(
            normalized_intent, False, risk_level, reason, command
        )

        return {
            "success": True,
            "intent": normalized_intent,
            "allowed": False,
            "risk_level": risk_level,
            "confirmation_required": True,
            "confirmation_valid": False,
            "execution_enabled": False,
            "reason": reason,
        }

    # Unknown or non-allowlisted actions are denied.
    if not is_intent_allowed(normalized_intent):
        reason = "Intent is not present in the permitted allowlist."

        record_audit_event(
            normalized_intent, False, risk_level, reason, command
        )

        return {
            "success": True,
            "intent": normalized_intent,
            "allowed": False,
            "risk_level": risk_level,
            "confirmation_required": is_confirmation_required(
                normalized_intent
            ),
            "confirmation_valid": False,
            "execution_enabled": False,
            "reason": reason,
        }

    confirmation_result = validate_confirmation(
        normalized_intent,
        confirmation,
    )

    if not confirmation_result["valid"]:
        reason = confirmation_result["message"]

        record_audit_event(
            normalized_intent, False, risk_level, reason, command
        )

        return {
            "success": True,
            "intent": normalized_intent,
            "allowed": False,
            "risk_level": risk_level,
            "confirmation_required": confirmation_result["required"],
            "confirmation_valid": False,
            "execution_enabled": False,
            "reason": reason,
        }

    reason = "Intent is permitted by the current read-only safety policy."

    record_audit_event(
        normalized_intent, True, risk_level, reason, command
    )

    return {
        "success": True,
        "intent": normalized_intent,
        "allowed": True,
        "risk_level": risk_level,
        "confirmation_required": confirmation_result["required"],
        "confirmation_valid": confirmation_result["valid"],
        "execution_enabled": True,
        "reason": reason,
    }


def get_safety_policy():
    """
    Return the current safety policy configuration.
    """
    return {
        "allowed_intents": sorted(ALLOWED_INTENTS),
        "blocked_intents": sorted(BLOCKED_INTENTS),
        "risk_levels": RISK_LEVELS.copy(),
        "confirmation_required_levels": sorted(
            CONFIRMATION_REQUIRED_LEVELS
        ),
        "file_deletion_enabled": False,
        "process_termination_enabled": False,
        "service_control_enabled": False,
        "system_modification_enabled": False,
        "audit_storage": "in_memory_only",
    }
