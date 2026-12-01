
import platform
import time
from datetime import datetime

import psutil


def monitor_service_status(
    service_name,
    sample_count=3,
    sample_interval=1.0
):
    """
    Monitor a Windows service over a finite number of samples.

    This function is strictly read-only.
    It does not start, stop, or modify any service.
    """

    start_time = time.perf_counter()

    result = {
        "success": False,
        "platform": platform.system(),
        "service_name": service_name,
        "sample_count_requested": sample_count,
        "sample_interval_seconds": sample_interval,
        "samples": [],
        "initial_status": None,
        "final_status": None,
        "status_changed": False,
        "transitions": [],
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    try:
        # Platform validation
        if platform.system() != "Windows":
            result["errors"].append(
                "Windows service monitoring is supported only on Windows."
            )
            return result

        # Input validation
        if not isinstance(service_name, str) or not service_name.strip():
            result["errors"].append(
                "service_name must be a non-empty string."
            )
            return result

        if (
            isinstance(sample_count, bool)
            or not isinstance(sample_count, int)
            or sample_count < 1
            or sample_count > 100
        ):
            result["errors"].append(
                "sample_count must be an integer between 1 and 100."
            )
            return result

        if (
            isinstance(sample_interval, bool)
            or not isinstance(sample_interval, (int, float))
            or not 0.1 <= sample_interval <= 60
        ):
            result["errors"].append(
                "sample_interval must be between 0.1 and 60 seconds."
            )
            return result

        previous_status = None

        for index in range(sample_count):
            try:
                service = psutil.win_service_get(service_name)

                current_status = service.status()
                current_pid = service.pid()

                sample = {
                    "sample_number": index + 1,
                    "timestamp": datetime.now().astimezone().isoformat(),
                    "status": current_status,
                    "pid": current_pid
                }

                result["samples"].append(sample)

                if previous_status is None:
                    result["initial_status"] = current_status

                elif current_status != previous_status:
                    result["transitions"].append({
                        "sample_number": index + 1,
                        "from": previous_status,
                        "to": current_status,
                        "timestamp": sample["timestamp"]
                    })

                previous_status = current_status
                result["final_status"] = current_status

            except psutil.NoSuchProcess as exc:
                result["errors"].append(
                    f"Service not found or unavailable: {exc}"
                )
                break

            except psutil.AccessDenied as exc:
                result["errors"].append(
                    f"Permission denied while monitoring service: {exc}"
                )

            except Exception as exc:
                result["errors"].append(
                    f"Unexpected monitoring error: "
                    f"{type(exc).__name__}: {exc}"
                )

            if index < sample_count - 1:
                time.sleep(sample_interval)

        result["status_changed"] = len(result["transitions"]) > 0
        result["success"] = len(result["samples"]) > 0

    except Exception as exc:
        result["errors"].append(
            f"Monitoring failed: {type(exc).__name__}: {exc}"
        )

    finally:
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )

    return result
