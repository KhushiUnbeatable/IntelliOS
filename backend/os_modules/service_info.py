
import platform
import time

import psutil


def get_service_info(service_name=None, limit=500):
    """
    Retrieve Windows service information.

    Args:
        service_name: Optional exact Windows service name.
                      If None, enumerate installed services.
        limit: Maximum number of services to return.

    Read-only operation. Does not start, stop, or modify services.
    """

    start_time = time.perf_counter()

    result = {
        "success": False,
        "platform": platform.system(),
        "service_count": 0,
        "returned_count": 0,
        "services": [],
        "status_summary": {},
        "startup_type_summary": {},
        "errors": [],
        "truncated": False,
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    # Validate limit
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
    ):
        result["errors"].append(
            "limit must be a positive integer."
        )
        return result

    # Validate service name
    if service_name is not None:
        if (
            not isinstance(service_name, str)
            or not service_name.strip()
        ):
            result["errors"].append(
                "service_name must be a non-empty string or None."
            )
            return result

        service_name = service_name.strip()

    # Windows-only functionality
    if platform.system() != "Windows":
        result["errors"].append(
            "Windows service information is supported only on Windows."
        )
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )
        return result

    try:
        if service_name is not None:
            # Retrieve one specific service
            service_objects = [
                psutil.win_service_get(service_name)
            ]
            result["service_count"] = 1

        else:
            # Enumerate installed Windows services
            service_objects = psutil.win_service_iter()

            enumeration_count = 0
            collected_services = []

            for service in service_objects:
                enumeration_count += 1

                if len(collected_services) < limit:
                    collected_services.append(service)

            result["service_count"] = enumeration_count
            result["truncated"] = enumeration_count > limit
            service_objects = collected_services

        for service in service_objects:
            try:
                data = service.as_dict()

                service_record = {
                    "name": data.get("name"),
                    "display_name": data.get("display_name"),
                    "status": data.get("status"),
                    "start_type": data.get("start_type"),
                    "pid": data.get("pid"),
                    "username": data.get("username"),
                    "description": data.get("description"),
                    "binary_path": data.get("binpath")
                }

                result["services"].append(service_record)

                status = service_record["status"] or "unknown"
                start_type = (
                    service_record["start_type"] or "unknown"
                )

                result["status_summary"][status] = (
                    result["status_summary"].get(status, 0) + 1
                )

                result["startup_type_summary"][start_type] = (
                    result["startup_type_summary"].get(
                        start_type, 0
                    ) + 1
                )

            except (
                psutil.AccessDenied,
                psutil.NoSuchProcess,
                psutil.Error
            ) as exc:
                result["errors"].append(
                    f"Could not read a service: {exc}"
                )

            except Exception as exc:
                result["errors"].append(
                    f"Unexpected service reading error: "
                    f"{type(exc).__name__}: {exc}"
                )

        result["returned_count"] = len(result["services"])

        # Enumeration succeeded, even if individual services
        # could not be read.
        result["success"] = (
            result["service_count"] > 0
            or (
                service_name is None
                and not result["errors"]
            )
        )

    except psutil.NoSuchProcess:
        result["errors"].append(
            f"Service not found: {service_name}"
        )

    except psutil.AccessDenied as exc:
        result["errors"].append(
            f"Access denied while reading services: {exc}"
        )

    except psutil.Error as exc:
        result["errors"].append(
            f"Service query failed: {exc}"
        )

    except Exception as exc:
        result["errors"].append(
            f"Unexpected error: {type(exc).__name__}: {exc}"
        )

    result["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    return result
