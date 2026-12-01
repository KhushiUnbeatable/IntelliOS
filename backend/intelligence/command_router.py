
import re
import platform
from datetime import datetime, timezone

from backend.os_modules.filesystem_navigation import is_folder_command
from backend.os_modules.file_locator import parse_locator_request


# --------------------------------------------------
# 1. INTENT DEFINITIONS
# --------------------------------------------------

INTENT_MAP = {
    "storage_overview": {
        "keywords": [
            "show my storage usage", "storage usage", "show storage usage",
            "storage overview", "drive details", "show my drives",
            "which drive has the most free space", "why is my drive almost full"
        ],
        "module": "backend.os_modules.storage_inventory",
        "function": "get_storage_inventory"
    },
    "storage_applications": {
        "keywords": [
            "show my installed applications", "installed applications",
            "installed apps", "show applications", "show apps"
        ],
        "module": "backend.os_modules.application_inventory",
        "function": "get_installed_applications"
    },
    "storage_games": {
        "keywords": [
            "show my installed games", "installed games", "games installed",
            "show games"
        ],
        "module": "backend.os_modules.application_inventory",
        "function": "get_installed_games"
    },
    "largest_files": {
        "keywords": [
            "which are my largest files", "show my largest files",
            "largest files", "show largest files"
        ],
        "module": "backend.os_modules.file_ranking_analysis",
        "function": "get_largest_files"
    },
    "largest_folders": {
        "keywords": [
            "show my largest folders", "largest folders",
            "show largest folders", "which folders use the most storage"
        ],
        "module": "backend.os_modules.file_ranking_analysis",
        "function": "get_largest_folders"
    },
    "duplicate_files": {
        "keywords": [
            "find duplicate files", "show duplicate files",
            "detect duplicate files", "duplicate file scan"
        ],
        "module": "backend.os_modules.duplicate_detection",
        "function": "get_duplicate_files"
    },
    "storage_recommendations": {
        "keywords": [
            "storage recommendations", "storage analysis report",
            "give me a storage report", "show storage recommendations",
            "storage problems", "potential storage problems"
        ],
        "module": "backend.os_modules.storage_recommendations",
        "function": "generate_storage_report"
    },
    "file_locator": {
        "keywords": [
            "locate files by name or type",
            "locate folders by name",
            "metadata file and folder locator",
        ],
        "module": "backend.os_modules.file_locator",
        "function": "locate_files"
    },
    "system_info": {
        "keywords": [
            "system information", "system info",
            "computer information", "computer details",
            "pc information", "pc details",
            "system details", "my laptop details",
            "tell me about my computer"
        ],
        "module": "backend.os_modules.system_info",
        "function": "get_system_info"
    },

    "cpu_monitor": {
        "keywords": [
            "cpu usage", "processor usage",
            "cpu information", "processor information",
            "cpu details", "processor details",
            "cpu", "processor"
        ],
        "module": "backend.os_modules.cpu_monitor",
        "function": "get_cpu_info"
    },

    "memory_monitor": {
        "keywords": [
            "memory usage", "ram usage",
            "memory information", "ram information",
            "memory details", "ram details",
            "memory", "ram"
        ],
        "module": "backend.os_modules.memory_analysis",
        "function": "get_memory_analysis"
    },

    "disk_monitor": {
        "keywords": [
            "disk usage", "drive usage",
            "disk information", "disk details",
            "free disk space", "hard drive information",
            "disk"
        ],
        "module": "backend.os_modules.disk_monitor",
        "function": "get_disk_info"
    },

    "network_monitor": {
        "keywords": [
            "network information", "network usage",
            "network status", "internet status",
            "internet connection", "internet speed",
            "network speed", "network"
        ],
        "module": "backend.os_modules.network_monitor",
        "function": "get_network_info"
    },
    "process_resource_monitor": {
        "keywords": [
            "what is consuming my cpu",
            "what is using my cpu",
            "which process is using my cpu",
            "cpu consuming processes",
            "top cpu consuming processes",
            "top cpu processes",
            "what is consuming my memory",
            "what is using my memory",
            "which apps are using the most memory",
            "which process is using the most ram",
            "memory consuming processes",
            "top memory processes",
            "top ram consuming processes",
            "resource consuming processes",
            "top resource consumers"
        ],
        "module": "backend.os_modules.process_manager",
        "function": "get_top_resource_consumers"
    },

    "process_manager": {
        "keywords": [
            "running processes", "process list",
            "top processes", "process information",
            "process details", "running applications",
            "processes"
        ],
        "module": "backend.os_modules.process_manager",
        "function": "get_process_management_report"
    },

    "file_system": {
        "keywords": [
            "file system", "file search",
            "search files", "find files",
            "folder size", "duplicate files",
            "find duplicate files", "junk files",
            "find junk files", "file management"
        ],
        "module": "backend.os_modules.file_system_manager",
        "function": "get_file_system_management_report"
    },

    "storage_manager": {
        "keywords": [
            "storage information", "storage devices",
            "disk io", "removable storage",
            "usb storage", "storage management",
            "storage"
        ],
        "module": "backend.os_modules.storage_manager",
        "function": "get_storage_management_report"
    },

    "service_manager": {
        "keywords": [
            "windows services", "service status",
            "background services", "service information",
            "service management", "running services",
            "services"
        ],
        "module": "backend.os_modules.service_manager",
        "function": "get_service_management_report"
    },

    "help": {
        "keywords": [
            "what can you do", "available commands",
            "show commands", "list commands",
            "how can you help me", "help"
        ],
        "module": None,
        "function": None
    }
}


# --------------------------------------------------
# 2. GREETING DEFINITIONS
# --------------------------------------------------

GREETING_KEYWORDS = [
    "hello",
    "hi",
    "hey",
    "hello intellios",
    "hi intellios",
    "hey intellios",
    "good morning",
    "good afternoon",
    "good evening"
]


# --------------------------------------------------
# 3. COMMAND NORMALIZATION
# --------------------------------------------------

def normalize_command(command):

    if not isinstance(command, str):
        return ""

    command = command.lower().strip()

    command = re.sub(
        r"[^\w\s-]",
        " ",
        command
    )

    command = re.sub(
        r"\s+",
        " ",
        command
    )

    return command.strip()


# --------------------------------------------------
# 4. PHRASE MATCHING
# --------------------------------------------------

def phrase_matches(command, phrase):

    pattern = (
        r"(?<!\w)"
        + re.escape(phrase)
        + r"(?!\w)"
    )

    return re.search(pattern, command) is not None


# --------------------------------------------------
# 5. GREETING DETECTION
# --------------------------------------------------

def detect_greeting(command):

    return any(
        command == greeting
        for greeting in GREETING_KEYWORDS
    )


# --------------------------------------------------
# 6. INTENT DETECTION
# --------------------------------------------------

def detect_intent(command):

    normalized = normalize_command(command)

    if not normalized:

        return {
            "success": False,
            "intent": "unknown",
            "intents": [],
            "confidence": 0.0,
            "status": "empty_command",
            "matched_keyword": None
        }

    # Greeting detection
    if detect_greeting(normalized):

        return {
            "success": True,
            "intent": "greeting",
            "intents": ["greeting"],
            "confidence": 1.0,
            "status": "greeting",
            "matched_keyword": None
        }

    if is_folder_command(command):
        return {
            "success": True,
            "intent": "storage_overview",
            "intents": ["storage_overview"],
            "confidence": 0.95,
            "status": "matched",
            "matched_keyword": "folder_navigation",
        }

    if parse_locator_request(command) is not None:
        return {
            "success": True,
            "intent": "file_locator",
            "intents": ["file_locator"],
            "confidence": 0.9,
            "status": "matched",
            "matched_keyword": "metadata_file_locator",
        }

    matches = []

    # Collect all matched keywords
    for intent, details in INTENT_MAP.items():

        for keyword in details["keywords"]:

            keyword = normalize_command(keyword)

            if phrase_matches(normalized, keyword):

                matches.append({
                    "intent": intent,
                    "keyword": keyword,
                    "length": len(keyword.split())
                })

    if not matches:

        return {
            "success": False,
            "intent": "unknown",
            "intents": [],
            "confidence": 0.0,
            "status": "not_understood",
            "matched_keyword": None
        }

    # Keep the longest matching phrase per intent.
    # This avoids counting "ram" and "ram usage"
    # as two separate intents.
    best_by_intent = {}

    for match in matches:

        intent = match["intent"]

        if (
            intent not in best_by_intent
            or match["length"] > best_by_intent[intent]["length"]
        ):
            best_by_intent[intent] = match

        # Specific process resource intent takes priority
    # over generic CPU/RAM monitoring.

    resource_match = best_by_intent.get(
        "process_resource_monitor"
    )

    if resource_match:

        resource_keyword = resource_match["keyword"].split()

        if "cpu" in resource_keyword:
            best_by_intent.pop("cpu_monitor", None)

        if "memory" in resource_keyword or "ram" in resource_keyword:
            best_by_intent.pop("memory_monitor", None)

    storage_intent_priorities = (
        "storage_overview",
        "storage_applications",
        "storage_games",
        "largest_files",
        "largest_folders",
        "duplicate_files",
        "storage_recommendations",
    )
    for storage_intent in storage_intent_priorities:
        if storage_intent in best_by_intent:
            best_by_intent.pop("storage_manager", None)
            best_by_intent.pop("disk_monitor", None)
            if storage_intent != "largest_files" and storage_intent != "largest_folders":
                best_by_intent.pop("file_system", None)

    selected_matches = list(best_by_intent.values())

    # Multiple different intents
    if len(selected_matches) > 1:

        detected_intents = [
            item["intent"]
            for item in selected_matches
        ]

        return {
            "success": True,
            "intent": "multiple",
            "intents": detected_intents,
            "confidence": 0.85,
            "status": "multiple_intents",
            "matched_keyword": None
        }

    selected = selected_matches[0]

    # Rule-based confidence estimate, not ML probability
    confidence = min(
        0.95,
        0.65 + (selected["length"] * 0.10)
    )

    if normalized == selected["keyword"]:
        confidence = 1.0

    return {
        "success": True,
        "intent": selected["intent"],
        "intents": [selected["intent"]],
        "confidence": round(confidence, 2),
        "status": "matched",
        "matched_keyword": selected["keyword"]
    }


# --------------------------------------------------
# 7. COMMAND ROUTING
# --------------------------------------------------

def route_command(command):

    normalized = normalize_command(command)

    detection = detect_intent(command)

    result = {
        "success": detection["success"],
        "command": command,
        "normalized_command": normalized,
        "intent": detection["intent"],
        "intents": detection["intents"],
        "confidence": detection["confidence"],
        "status": detection["status"],
        "matched_keyword": detection["matched_keyword"],
        "modules": [],
        "execution_enabled": False,
        "platform": platform.system(),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    # Add module details only for recognized OS intents
    for intent in detection["intents"]:

        if intent in INTENT_MAP:

            details = INTENT_MAP[intent]

            result["modules"].append({
                "intent": intent,
                "module": details["module"],
                "function": details["function"]
            })

    # Backward-compatible single module fields
    if len(result["modules"]) == 1:

        result["module"] = result["modules"][0]["module"]
        result["function"] = result["modules"][0]["function"]

    else:

        result["module"] = None
        result["function"] = None

    return result


# --------------------------------------------------
# 8. AVAILABLE COMMANDS
# --------------------------------------------------

def get_available_commands():

    return {
        "success": True,
        "total_intents": len(INTENT_MAP),
        "intents": {
            intent: details["keywords"]
            for intent, details in INTENT_MAP.items()
        }
    }


# --------------------------------------------------
# 9. AVAILABLE GREETINGS
# --------------------------------------------------

def get_available_greetings():

    return GREETING_KEYWORDS.copy()
