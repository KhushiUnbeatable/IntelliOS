
import platform
import time

import psutil


def search_services(
    query,
    status=None,
    start_type=None,
    limit=100
):
    """
    Search Windows services using:
    - Service name
    - Display name
    - Description
    - Service status
    - Startup type

    Optional filters:
    - status: running, stopped, paused, etc.
    - start_type: automatic, manual, disabled, etc.

    Read-only operation.
    """

    start_time = time.perf_counter()

    result = {
        "success": False,
        "platform": platform.system(),
        "query": query,
        "matched_count": 0,
        "returned_count": 0,
        "services": [],
        "errors": [],
        "truncated": False,
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    # Validate query
    if not isinstance(query, str) or not query.strip():
        result["errors"].append(
            "query must be a non-empty string."
        )
        return result

    query = query.strip().casefold()
    result["query"] = query

    # Validate optional filters
    if status is not None:
        if not isinstance(status, str) or not status.strip():
            result["errors"].append(
                "status must be a non-empty string or None."
            )
            return result

        status = status.strip().casefold()

    if start_type is not None:
        if not isinstance(start_type, str) or not start_type.strip():
            result["errors"].append(
                "start_type must be a non-empty string or None."
            )
            return result

        start_type = start_type.strip().casefold()

    # Validate result limit
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
    ):
        result["errors"].append(
            "limit must be a positive integer."
        )
        return result

    # Windows-only service search
    if platform.system() != "Windows":
        result["errors"].append(
            "Service search is currently supported only on Windows."
        )
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )
        return result

    try:
        matched_count = 0

        for service in psutil.win_service_iter():
            try:
                data = service.as_dict()

                name = data.get("name") or ""
                display_name = data.get("display_name") or ""
                description = data.get("description") or ""
                service_status = (
                    data.get("status") or "unknown"
                ).casefold()
                service_start_type = (
                    data.get("start_type") or "unknown"
                ).casefold()

                # Apply optional filters
                if status is not None:
                    if service_status != status:
                        continue

                if start_type is not None:
                    if service_start_type != start_type:
                        continue

                # Search across service text fields
                searchable_text = " ".join([
                    name,
                    display_name,
                    description
                ]).casefold()

                if query not in searchable_text:
                    continue

                matched_count += 1

                # Store only up to the requested limit
                if len(result["services"]) < limit:
                    result["services"].append({
                        "name": name,
                        "display_name": display_name,
                        "status": data.get("status"),
                        "start_type": data.get("start_type"),
                        "pid": data.get("pid"),
                        "username": data.get("username"),
                        "description": description,
                        "binary_path": data.get("binpath")
                    })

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
                    f"Unexpected service error: "
                    f"{type(exc).__name__}: {exc}"
                )

        result["matched_count"] = matched_count
        result["returned_count"] = len(result["services"])
        result["truncated"] = matched_count > limit

        # Individual service errors do not invalidate
        # a successfully completed enumeration.
        result["success"] = True

    except psutil.Error as exc:
        result["errors"].append(
            f"Service enumeration failed: {exc}"
        )

    except Exception as exc:
        result["errors"].append(
            f"Unexpected search error: {type(exc).__name__}: {exc}"
        )

    result["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    return result
