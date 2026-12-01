
import time
import psutil


def _counter_to_dict(counter):
    """Convert psutil disk I/O counter into a dictionary."""

    if counter is None:
        return None

    fields = [
        "read_count",
        "write_count",
        "read_bytes",
        "write_bytes",
        "read_time",
        "write_time"
    ]

    result = {}

    for field in fields:
        value = getattr(counter, field, None)

        if value is not None:
            result[field] = int(value)

    return result


def _get_total_counters(counters):
    """Calculate total counters across available disks."""

    if not counters:
        return None

    totals = {}

    for counter in counters.values():
        data = _counter_to_dict(counter)

        if data is None:
            continue

        for field, value in data.items():
            totals[field] = totals.get(field, 0) + value

    return totals if totals else None


def _calculate_activity(before, after, elapsed):
    """Calculate I/O activity between two samples."""

    if before is None or after is None or elapsed <= 0:
        return None

    delta = {}

    for field in [
        "read_count",
        "write_count",
        "read_bytes",
        "write_bytes",
        "read_time",
        "write_time"
    ]:

        if field not in before or field not in after:
            continue

        difference = after[field] - before[field]

        if difference < 0:
            return None

        delta[field] = difference

    read_bytes = delta.get("read_bytes", 0)
    write_bytes = delta.get("write_bytes", 0)

    return {
        "read_operations_per_sec": round(
            delta.get("read_count", 0) / elapsed, 2
        ),

        "write_operations_per_sec": round(
            delta.get("write_count", 0) / elapsed, 2
        ),

        "read_bytes_per_sec": round(
            read_bytes / elapsed, 2
        ),

        "write_bytes_per_sec": round(
            write_bytes / elapsed, 2
        ),

        "read_mib_per_sec": round(
            read_bytes / elapsed / (1024 ** 2), 4
        ),

        "write_mib_per_sec": round(
            write_bytes / elapsed / (1024 ** 2), 4
        )
    }


def get_disk_io_info(sample_interval=1.0, per_disk=True):
    """
    Monitor disk I/O counters and calculate activity rates.

    Args:
        sample_interval: Time between samples in seconds.
        per_disk: Whether to collect individual disk information.

    Returns:
        Dictionary containing cumulative counters and I/O rates.

    Read-only operation. No disk settings or files are modified.
    """

    if (
        isinstance(sample_interval, bool)
        or not isinstance(sample_interval, (int, float))
        or not 0.1 <= sample_interval <= 60
    ):
        return {
            "success": False,
            "error": "sample_interval must be between 0.1 and 60 seconds."
        }

    if not isinstance(per_disk, bool):
        return {
            "success": False,
            "error": "per_disk must be a boolean value."
        }

    try:
        first = psutil.disk_io_counters(perdisk=per_disk)

        if first is None or first == {}:
            return {
                "success": False,
                "error": "Disk I/O counters are unavailable."
            }

        start_time = time.perf_counter()

        time.sleep(sample_interval)

        second = psutil.disk_io_counters(perdisk=per_disk)

        elapsed = time.perf_counter() - start_time

        if second is None or second == {}:
            return {
                "success": False,
                "error": "Disk I/O counters became unavailable."
            }

        if per_disk:
            before_total = _get_total_counters(first)
            after_total = _get_total_counters(second)
        else:
            before_total = _counter_to_dict(first)
            after_total = _counter_to_dict(second)

        if before_total is None or after_total is None:
            return {
                "success": False,
                "error": "Unable to calculate total disk counters."
            }

        system_activity = _calculate_activity(
            before_total,
            after_total,
            elapsed
        )

        if system_activity is None:
            return {
                "success": False,
                "error": "Disk counters changed unexpectedly."
            }

        system_counters = {
            "cumulative": after_total,
            "activity": system_activity
        }

        disk_details = {}

        if per_disk:

            for device, counter in second.items():

                current = _counter_to_dict(counter)

                previous_counter = first.get(device)

                previous = _counter_to_dict(previous_counter)

                if current is None:
                    continue

                activity = _calculate_activity(
                    previous,
                    current,
                    elapsed
                )

                disk_details[device] = {
                    "cumulative": current,
                    "activity": activity
                }

        return {
            "success": True,
            "sample_interval_seconds": round(elapsed, 3),
            "system": system_counters,
            "per_disk": disk_details,
            "disk_count": len(disk_details),
            "action_taken": "Read-only monitoring. No disk settings or files modified."
        }

    except psutil.Error as error:
        return {
            "success": False,
            "error": f"Disk monitoring error: {error}"
        }

    except OSError as error:
        return {
            "success": False,
            "error": f"Operating system error: {error}"
        }

    except Exception as error:
        return {
            "success": False,
            "error": f"Unexpected error: {error}"
        }


if __name__ == "__main__":

    print("\n========== INTELLIOS DISK I/O MONITOR ==========")

    result = get_disk_io_info(
        sample_interval=1.0,
        per_disk=True
    )

    print("\nSuccess:", result.get("success"))

    if result.get("success"):

        print("Sample Interval:",
              result["sample_interval_seconds"], "seconds")

        print("Detected Disks:", result["disk_count"])

        print("\nSystem Cumulative Counters:")
        print(result["system"]["cumulative"])

        print("\nSystem I/O Activity:")
        print(result["system"]["activity"])

        print("\nIndividual Disk Activity:")

        for device, details in result["per_disk"].items():
            print(f"\nDisk: {device}")
            print("Cumulative:", details["cumulative"])
            print("Activity:", details["activity"])

        print("\nAction Taken:", result["action_taken"])

    else:
        print("Error:", result.get("error"))

    print("\n========== DISK I/O TEST COMPLETED ==========")
