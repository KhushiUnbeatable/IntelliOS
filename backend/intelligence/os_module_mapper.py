
import importlib
import inspect

from backend.intelligence.command_router import INTENT_MAP


# Internal intents that are not exposed through normal command routing.
INTERNAL_INTENTS = {
    "process_inspection": {
        "module": "backend.os_modules.process_manager",
        "function": "get_process_inspection_report"
    }
}


# --------------------------------------------------
# 1. MAP A SINGLE INTENT TO ITS OS MODULE
# --------------------------------------------------

def map_single_intent(intent):

    # Greeting does not require an OS module.
    if intent == "greeting":

        return {
            "success": True,
            "intent": intent,
            "module": None,
            "function": None,
            "function_signature": None,
            "parameters": [],
            "type": "non_os_intent"
        }

    # Check internal intents first, then normal router intents.
    if intent in INTERNAL_INTENTS:
        details = INTERNAL_INTENTS[intent]

    elif intent in INTENT_MAP:
        details = INTENT_MAP[intent]

    else:
        return {
            "success": False,
            "intent": intent,
            "error": "Unknown intent."
        }

    module_path = details["module"]
    function_name = details["function"]

    # Help and other non-OS intents.
    if module_path is None or function_name is None:

        return {
            "success": True,
            "intent": intent,
            "module": None,
            "function": None,
            "function_signature": None,
            "parameters": [],
            "type": "non_os_intent"
        }

    try:

        module = importlib.import_module(module_path)

        function = getattr(module, function_name, None)

        if function is None or not callable(function):

            return {
                "success": False,
                "intent": intent,
                "module": module_path,
                "function": function_name,
                "error": "Configured function not found or not callable."
            }

        signature = inspect.signature(function)

        parameters = []

        for name, parameter in signature.parameters.items():

            parameters.append({
                "name": name,
                "kind": str(parameter.kind),
                "required": (
                    parameter.default is inspect.Parameter.empty
                    and parameter.kind not in (
                        inspect.Parameter.VAR_POSITIONAL,
                        inspect.Parameter.VAR_KEYWORD
                    )
                )
            })

        return {
            "success": True,
            "intent": intent,
            "module": module_path,
            "function": function_name,
            "function_signature": str(signature),
            "parameters": parameters,
            "type": "os_module"
        }

    except ImportError as error:

        return {
            "success": False,
            "intent": intent,
            "module": module_path,
            "function": function_name,
            "error": f"Module import failed: {error}"
        }

    except (AttributeError, TypeError, ValueError) as error:

        return {
            "success": False,
            "intent": intent,
            "module": module_path,
            "function": function_name,
            "error": f"Function inspection failed: {error}"
        }


# --------------------------------------------------
# 2. MAP ALL INTENTS FROM ROUTER RESULT
# --------------------------------------------------

def map_os_modules(route_result):

    if not isinstance(route_result, dict):

        return {
            "success": False,
            "error": "Route result must be a dictionary.",
            "mapped_modules": [],
            "execution_enabled": False
        }

    intents = route_result.get("intents", [])

    if not isinstance(intents, list) or not intents:

        return {
            "success": False,
            "error": "No valid intents found in route result.",
            "mapped_modules": [],
            "execution_enabled": False
        }

    mapped_modules = []

    for intent in intents:

        result = map_single_intent(intent)

        mapped_modules.append(result)

    successful = all(
        item["success"]
        for item in mapped_modules
    )

    return {
        "success": successful,
        "original_command": route_result.get("command"),
        "detected_intents": intents,
        "total_intents": len(intents),
        "mapped_count": sum(
            1 for item in mapped_modules
            if item["success"]
        ),
        "failed_count": sum(
            1 for item in mapped_modules
            if not item["success"]
        ),
        "mapped_modules": mapped_modules,
        "execution_enabled": False,
        "functions_executed": False
    }
