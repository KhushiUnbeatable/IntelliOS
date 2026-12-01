
import importlib
import inspect
import platform
from datetime import datetime, timezone

from backend.intelligence.command_router import (
    route_command,
    get_available_commands
)

from backend.intelligence.os_module_mapper import (
    map_os_modules
)

from backend.intelligence.safety_manager import (
    check_permission,
    get_safety_policy,
    get_audit_log
)
from backend.os_modules.filesystem_navigation import is_folder_command


# ==================================================
# 1. SAFE EXECUTION ALLOWLIST
# ==================================================

SAFE_EXECUTION_ALLOWLIST = {
    "system_info": {
        "module": "backend.os_modules.system_info",
        "function": "get_system_info"
    },

    "cpu_monitor": {
        "module": "backend.os_modules.cpu_monitor",
        "function": "get_cpu_info"
    },

    "memory_monitor": {
        "module": "backend.os_modules.memory_analysis",
        "function": "get_memory_analysis"
    },

    "disk_monitor": {
        "module": "backend.os_modules.disk_monitor",
        "function": "get_disk_info"
    },

    "network_monitor": {
        "module": "backend.os_modules.network_monitor",
        "function": "get_network_info"
    },

    "process_resource_monitor": {
        "module": "backend.os_modules.process_manager",
        "function": "get_top_resource_consumers"
    },

    # Dedicated read-only process inspection.
    # Generic process management is NOT allowlisted.

    "process_inspection": {
        "module": "backend.os_modules.process_manager",
        "function": "get_process_inspection_report"
    },
    "storage_overview": {
        "module": "backend.os_modules.storage_inventory",
        "function": "get_storage_inventory"
    },
    "storage_applications": {
        "module": "backend.os_modules.application_inventory",
        "function": "get_installed_applications"
    },
    "storage_games": {
        "module": "backend.os_modules.application_inventory",
        "function": "get_installed_games"
    },
    "largest_files": {
        "module": "backend.os_modules.file_ranking_analysis",
        "function": "get_largest_files"
    },
    "largest_folders": {
        "module": "backend.os_modules.file_ranking_analysis",
        "function": "get_largest_folders"
    },
    "duplicate_files": {
        "module": "backend.os_modules.duplicate_detection",
        "function": "get_duplicate_files"
    },
    "storage_recommendations": {
        "module": "backend.os_modules.storage_recommendations",
        "function": "generate_storage_report"
    },
    "file_locator": {
        "module": "backend.os_modules.file_locator",
        "function": "locate_files"
    }
}


# ==================================================
# 2. RESPONSE BUILDER
# ==================================================

def create_response(
    success,
    command,
    status,
    message,
    results=None,
    execution_enabled=False
):

    results = results if results is not None else []

    return {
        "success": success,
        "command": command,
        "status": status,
        "message": message,
        "results": results,
        "execution_enabled": execution_enabled,
        "functions_executed": any(
            item.get("executed", False)
            for item in results
            if isinstance(item, dict)
        ),
        "platform": platform.system(),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ==================================================
# 3. EXECUTE ONE APPROVED INTENT
# ==================================================

def execute_single_intent(
    mapped_item,
    command=None,
    confirmation=None,
    function_args=None,
):

    # ----------------------------------------------
    # INPUT VALIDATION
    # ----------------------------------------------

    if not isinstance(mapped_item, dict):

        return {
            "success": False,
            "executed": False,
            "intent": None,
            "error": "Invalid mapping result."
        }

    intent = mapped_item.get("intent")

    if not mapped_item.get("success"):

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "error": mapped_item.get(
                "error",
                "Intent mapping failed."
            )
        }

    if mapped_item.get("type") != "os_module":

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "error": "Non-OS intent cannot execute an OS function."
        }

    # ----------------------------------------------
    # STEP 1: SAFETY PERMISSION CHECK
    # ----------------------------------------------

    permission_result = check_permission(
        intent=intent,
        confirmation=confirmation,
        command=command
    )

    if not permission_result.get("allowed"):

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "permission": permission_result,
            "error": (
                "Execution blocked by Safety Manager: "
                + permission_result.get(
                    "reason",
                    "Permission denied."
                )
            )
        }

    # ----------------------------------------------
    # STEP 2: EXECUTION ALLOWLIST CHECK
    # ----------------------------------------------

    allowed = SAFE_EXECUTION_ALLOWLIST.get(intent)

    if allowed is None:

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "permission": permission_result,
            "error": "Execution blocked: intent is not allowlisted."
        }

    folder_navigation = intent == "storage_overview" and is_folder_command(command or "")
    if folder_navigation:
        module_path = "backend.os_modules.filesystem_navigation"
        function_name = "execute_folder_command"
    else:
        module_path = mapped_item.get("module")
        function_name = mapped_item.get("function")

    # ----------------------------------------------
    # STEP 3: EXACT MODULE-FUNCTION VERIFICATION
    # ----------------------------------------------

    primary_function = (allowed["module"], allowed["function"])
    folder_navigation_function = (
        "backend.os_modules.filesystem_navigation",
        "execute_folder_command",
    )
    allowed_functions = {primary_function}
    if intent == "storage_overview":
        allowed_functions.add(folder_navigation_function)

    if (module_path, function_name) not in allowed_functions:

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "permission": permission_result,
            "error": "Execution blocked: module/function mismatch."
        }

    # ----------------------------------------------
    # STEP 4: IMPORT AND VALIDATE FUNCTION
    # ----------------------------------------------

    try:

        module = importlib.import_module(module_path)

        function = getattr(module, function_name, None)

        if function is None or not callable(function):

            return {
                "success": False,
                "executed": False,
                "intent": intent,
                "permission": permission_result,
                "error": "Configured function is unavailable."
            }

        signature = inspect.signature(function)

        required_parameters = [
            parameter.name
            for parameter in signature.parameters.values()
            if (
                parameter.default is inspect.Parameter.empty
                and parameter.kind not in (
                    inspect.Parameter.VAR_POSITIONAL,
                    inspect.Parameter.VAR_KEYWORD
                )
            )
        ]

        # ------------------------------------------
        # STEP 4.1: CONTROLLED ARGUMENT VALIDATION
        # ------------------------------------------

        if function_args is None:
            function_args = {}

        if not isinstance(function_args, dict):

            return {
                "success": False,
                "executed": False,
                "intent": intent,
                "error": "Function arguments must be a dictionary."
            }

        if folder_navigation:
            if set(function_args.keys()) != {"command", "current_path"}:
                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": "Folder navigation requires only the command and prior folder context.",
                }
            if (
                function_args["command"] != command
                or (
                    function_args["current_path"] is not None
                    and not isinstance(function_args["current_path"], str)
                )
                or required_parameters != ["command"]
            ):
                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": "Folder navigation arguments or function signature are invalid.",
                }

        elif intent == "file_locator":
            allowed_argument_names = {"command", "current_path"}
            if "max_seconds" in function_args:
                allowed_argument_names.add("max_seconds")
                max_seconds = function_args["max_seconds"]
                if (
                    isinstance(max_seconds, bool)
                    or not isinstance(max_seconds, (int, float))
                    or not 0.01 <= max_seconds <= 60
                ):
                    return {
                        "success": False,
                        "executed": False,
                        "intent": intent,
                        "error": "File locator max_seconds must be between 0.01 and 60.",
                    }
            if "max_scan_entries" in function_args:
                allowed_argument_names.add("max_scan_entries")
                max_scan_entries = function_args["max_scan_entries"]
                if (
                    isinstance(max_scan_entries, bool)
                    or not isinstance(max_scan_entries, int)
                    or not 1 <= max_scan_entries <= 100000
                ):
                    return {
                        "success": False,
                        "executed": False,
                        "intent": intent,
                        "error": "File locator max_scan_entries must be between 1 and 100000.",
                    }
            if set(function_args.keys()) != allowed_argument_names:
                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": "File locator requires only the command and prior folder context.",
                }
            if (
                function_args["command"] != command
                or (
                    function_args["current_path"] is not None
                    and not isinstance(function_args["current_path"], str)
                )
                or required_parameters != ["command"]
            ):
                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": "File locator arguments or function signature are invalid.",
                }

        elif intent == "process_inspection":

            # Only PID is permitted.

            if set(function_args.keys()) != {"pid"}:

                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": (
                        "Process inspection requires "
                        "only a PID argument."
                    )
                }

            pid = function_args["pid"]

            if (
                not isinstance(pid, int)
                or isinstance(pid, bool)
                or pid <= 0
            ):

                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": "PID must be a positive integer."
                }

            if required_parameters != ["pid"]:

                return {
                    "success": False,
                    "executed": False,
                    "intent": intent,
                    "error": (
                        "Process inspection function "
                        "signature mismatch."
                    )
                }

        elif function_args:

            return {
                "success": False,
                "executed": False,
                "intent": intent,
                "error": "Arguments are not permitted for this intent."
            }

        elif required_parameters:

            return {
                "success": False,
                "executed": False,
                "intent": intent,
                "permission": permission_result,
                "error": (
                    "Execution blocked: function requires "
                    "unsupported parameters."
                )
            }

        # ------------------------------------------
        # STEP 5: EXECUTE APPROVED FUNCTION
        # ------------------------------------------

        if folder_navigation:
            output = function(
                command=function_args["command"],
                current_path=function_args["current_path"],
            )

        elif intent == "file_locator":
            locator_args = {
                "command": function_args["command"],
                "current_path": function_args["current_path"],
            }
            if "max_seconds" in function_args:
                locator_args["max_seconds"] = function_args["max_seconds"]
            if "max_scan_entries" in function_args:
                locator_args["max_scan_entries"] = function_args["max_scan_entries"]
            output = function(
                **locator_args,
            )

        elif intent == "process_inspection":

            output = function(
                pid=function_args["pid"]
            )

        else:

            output = function()

        return {
            "success": True,
            "executed": True,
            "intent": intent,
            "module": module_path,
            "function": function_name,
            "permission": permission_result,
            "data": output
        }

    except Exception as error:

        return {
            "success": False,
            "executed": False,
            "intent": intent,
            "module": module_path,
            "function": function_name,
            "permission": permission_result,
            "error": f"{type(error).__name__}: {error}"
        }


# ==================================================
# 4. EXECUTE MULTIPLE INTENTS
# ==================================================

def execute_multiple_intents(
    mapped_modules,
    command=None,
    confirmation=None,
    function_args=None,
    folder_context_path=None,
    locator_max_seconds=None,
    locator_max_scan_entries=None,
):

    results = []

    for mapped_item in mapped_modules:

        try:

            # Only the dedicated inspection intent
            # receives the supplied PID arguments.

            item_args = (
                function_args
                if (
                    isinstance(mapped_item, dict)
                    and mapped_item.get("intent") == "process_inspection"
                )
                else {
                    "command": command,
                    "current_path": folder_context_path,
                }
                if (
                    isinstance(mapped_item, dict)
                    and mapped_item.get("intent") == "file_locator"
                )
                else {
                    "command": command,
                    "current_path": folder_context_path,
                }
                if (
                    isinstance(mapped_item, dict)
                    and mapped_item.get("intent") == "storage_overview"
                    and is_folder_command(command or "")
                )
                else None
            )
            if (
                isinstance(mapped_item, dict)
                and mapped_item.get("intent") == "file_locator"
                and locator_max_seconds is not None
            ):
                item_args["max_seconds"] = locator_max_seconds
            if (
                isinstance(mapped_item, dict)
                and mapped_item.get("intent") == "file_locator"
                and locator_max_scan_entries is not None
            ):
                item_args["max_scan_entries"] = locator_max_scan_entries

            result = execute_single_intent(
                mapped_item=mapped_item,
                command=command,
                confirmation=confirmation,
                function_args=item_args,
            )

        except Exception as error:

            result = {
                "success": False,
                "executed": False,
                "intent": (
                    mapped_item.get("intent")
                    if isinstance(mapped_item, dict)
                    else None
                ),
                "error": f"{type(error).__name__}: {error}"
            }

        results.append(result)

    return results


# ==================================================
# 5. MAIN COMMAND EXECUTION ENGINE
# ==================================================

def execute_command(
    command,
    confirmation=None,
    folder_context_path=None,
    locator_max_seconds=None,
    locator_max_scan_entries=None,
):

    # ----------------------------------------------
    # STEP 1: VALIDATE COMMAND
    # ----------------------------------------------

    if not isinstance(command, str) or not command.strip():

        return create_response(
            success=False,
            command=command,
            status="invalid_command",
            message="Please provide a valid command."
        )

    if locator_max_seconds is not None and (
        isinstance(locator_max_seconds, bool)
        or not isinstance(locator_max_seconds, (int, float))
        or not 0.01 <= locator_max_seconds <= 60
    ):
        return create_response(
            success=False,
            command=command,
            status="invalid_arguments",
            message="File locator time budget must be between 0.01 and 60 seconds.",
        )

    if locator_max_scan_entries is not None and (
        isinstance(locator_max_scan_entries, bool)
        or not isinstance(locator_max_scan_entries, int)
        or not 1 <= locator_max_scan_entries <= 100000
    ):
        return create_response(
            success=False,
            command=command,
            status="invalid_arguments",
            message="File locator scan budget must be between 1 and 100000 entries.",
        )

    # ----------------------------------------------
    # STEP 2: ROUTE COMMAND
    # ----------------------------------------------

    try:

        route_result = route_command(command)

    except Exception as error:

        return create_response(
            success=False,
            command=command,
            status="routing_error",
            message=f"Command routing failed: {error}"
        )

    if not route_result.get("success"):

        return create_response(
            success=False,
            command=command,
            status=route_result.get(
                "status",
                "not_understood"
            ),
            message="Sorry, I could not understand your command."
        )

    intent = route_result.get("intent")

    # ----------------------------------------------
    # STEP 3: GREETING
    # ----------------------------------------------

    if intent == "greeting":

        return create_response(
            success=True,
            command=command,
            status="greeting",
            message="Hello! I am IntelliOS. How can I help you?"
        )

    # ----------------------------------------------
    # STEP 4: HELP
    # ----------------------------------------------

    if intent == "help":

        return create_response(
            success=True,
            command=command,
            status="help",
            message=(
                "Here are the commands currently "
                "recognized by IntelliOS."
            ),
            results=[get_available_commands()]
        )

    # ----------------------------------------------
    # STEP 5: MAP OS MODULES
    # ----------------------------------------------

    try:

        mapping_result = map_os_modules(route_result)

    except Exception as error:

        return create_response(
            success=False,
            command=command,
            status="mapping_error",
            message=f"Module mapping failed: {error}"
        )

    if not mapping_result.get("success"):

        return create_response(
            success=False,
            command=command,
            status="mapping_failed",
            message="One or more intents could not be mapped."
        )

    # ----------------------------------------------
    # STEP 6: SAFETY CHECK + EXECUTION
    # ----------------------------------------------

    execution_results = execute_multiple_intents(
        mapped_modules=mapping_result.get(
            "mapped_modules",
            []
        ),
        command=command,
        confirmation=confirmation,
        folder_context_path=folder_context_path,
        locator_max_seconds=locator_max_seconds,
        locator_max_scan_entries=locator_max_scan_entries,
    )

    # ----------------------------------------------
    # STEP 7: EXECUTION STATISTICS
    # ----------------------------------------------

    total_operations = len(execution_results)

    successful_operations = sum(
        1 for item in execution_results
        if item.get("success")
    )

    failed_operations = (
        total_operations - successful_operations
    )

    blocked_operations = sum(
        1 for item in execution_results
        if (
            isinstance(item.get("permission"), dict)
            and not item["permission"].get("allowed")
        )
    )

    if total_operations == 0:

        status = "no_operations"
        success = False
        message = "No executable operations were found."

    elif failed_operations == 0:

        status = "execution_success"
        success = True
        message = "All requested operations executed successfully."

    elif successful_operations > 0:

        status = "partial_success"
        success = True
        message = "Some operations succeeded; others failed."

    elif blocked_operations > 0:

        status = "permission_denied"
        success = False
        message = "Execution blocked by IntelliOS safety policy."

    else:

        status = "execution_failed"
        success = False
        message = "No requested operation could be executed."

    # ----------------------------------------------
    # STEP 8: BUILD FINAL RESPONSE
    # ----------------------------------------------

    response = create_response(
        success=success,
        command=command,
        status=status,
        message=message,
        results=execution_results,
        execution_enabled=any(
            item.get("executed", False)
            for item in execution_results
        )
    )

    response["total_operations"] = total_operations
    response["successful_operations"] = successful_operations
    response["failed_operations"] = failed_operations
    response["blocked_operations"] = blocked_operations

    return response


# ==================================================
# 6. EXECUTION SAFETY INFORMATION
# ==================================================

def get_execution_safety_info():

    policy = get_safety_policy()

    return {
        "success": True,
        "allowed_intents": list(
            SAFE_EXECUTION_ALLOWLIST.keys()
        ),
        "total_allowed_intents": len(
            SAFE_EXECUTION_ALLOWLIST
        ),
        "safety_policy": policy,
        "read_only_execution": True,
        "file_deletion_enabled": False,
        "process_termination_enabled": False,
        "service_control_enabled": False,
        "system_modification_enabled": False
    }


# ==================================================
# 7. AUDIT LOG ACCESS
# ==================================================

def get_execution_audit_log(limit=100):

    return get_audit_log(limit=limit)
