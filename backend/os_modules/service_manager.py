
import time

from backend.os_modules.service_info import get_service_info
from backend.os_modules.service_search import search_services
from backend.os_modules.service_status_monitor import (
    monitor_service_status
)
from backend.os_modules.service_dependencies import (
    get_service_dependencies
)
from backend.os_modules.service_control import (
    preview_service_action
)


def get_service_management_report(
    service_name=None,
    search_query=None,
    action=None,
    sample_count=3,
    sample_interval=1.0,
    service_limit=100
):
    """
    Integrate all IntelliOS background service modules.

    All operations are read-only.
    Service actions are preview-only.
    """

    start_time = time.perf_counter()

    report = {
        "success": False,
        "platform": "Windows",
        "service_name": service_name,
        "discovery": None,
        "search": None,
        "status_monitoring": None,
        "dependencies": None,
        "action_preview": None,
        "module_summary": {
            "total_modules": 0,
            "successful_modules": 0,
            "failed_modules": 0
        },
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    modules = []

    try:
        # 1. Service discovery
        discovery = get_service_info(limit=service_limit)
        report["discovery"] = discovery
        modules.append(("discovery", discovery))

        # 2. Optional service search
        if search_query is not None:
            search = search_services(
                query=search_query,
                limit=service_limit
            )
            report["search"] = search
            modules.append(("search", search))

        # 3. Optional service status monitoring
        if service_name is not None:
            monitoring = monitor_service_status(
                service_name=service_name,
                sample_count=sample_count,
                sample_interval=sample_interval
            )
            report["status_monitoring"] = monitoring
            modules.append(("status_monitoring", monitoring))

            # 4. Service dependencies and metadata
            dependency_info = get_service_dependencies(
                service_name=service_name
            )
            report["dependencies"] = dependency_info
            modules.append(("dependencies", dependency_info))

        # 5. Optional action preview
        if service_name is not None and action is not None:
            action_preview = preview_service_action(
                service_name=service_name,
                action=action
            )
            report["action_preview"] = action_preview
            modules.append(("action_preview", action_preview))

        successful = sum(
            1 for _, module in modules
            if module.get("success") is True
        )

        failed = len(modules) - successful

        report["module_summary"] = {
            "total_modules": len(modules),
            "successful_modules": successful,
            "failed_modules": failed
        }

        for module_name, module in modules:
            for error in module.get("errors", []):
                report["errors"].append({
                    "module": module_name,
                    "message": error
                })

        report["success"] = (
            len(modules) > 0 and failed == 0
        )

    except Exception as exc:
        report["errors"].append({
            "module": "integration",
            "message": f"{type(exc).__name__}: {exc}"
        })

    finally:
        report["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )

    return report
