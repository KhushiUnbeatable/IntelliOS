
import psutil
import time


BYTES_PER_MB = 1024 ** 2
BYTES_PER_GB = 1024 ** 3


def bytes_to_mb(value):
    """Convert bytes into MB."""

    return round(value / BYTES_PER_MB, 2)


def bytes_to_gb(value):
    """Convert bytes into GB."""

    return round(value / BYTES_PER_GB, 2)


def get_physical_memory_info():
    """Retrieve physical RAM information."""

    memory = psutil.virtual_memory()

    return {
        "total_gb": bytes_to_gb(memory.total),
        "used_gb": bytes_to_gb(memory.used),
        "available_gb": bytes_to_gb(memory.available),
        "free_gb": bytes_to_gb(memory.free),
        "usage_percent": round(memory.percent, 2),
        "available_percent": round(
            (memory.available / memory.total) * 100, 2
        ) if memory.total > 0 else None
    }


def get_virtual_memory_info():
    """Retrieve system swap/pagefile statistics."""

    try:
        memory = psutil.swap_memory()

        return {
            "total_gb": bytes_to_gb(memory.total),
            "used_gb": bytes_to_gb(memory.used),
            "free_gb": bytes_to_gb(memory.free),
            "usage_percent": round(memory.percent, 2),
            "swap_in_mb": bytes_to_mb(memory.sin),
            "swap_out_mb": bytes_to_mb(memory.sout)
        }
    except Exception as error:
        return {
            "total_gb": 0.0,
            "used_gb": 0.0,
            "free_gb": 0.0,
            "usage_percent": 0.0,
            "swap_in_mb": 0.0,
            "swap_out_mb": 0.0,
            "note": "Swap/pagefile counters unavailable on this system."
        }


def get_memory_pressure():
    """Estimate memory pressure using available physical RAM."""

    memory = psutil.virtual_memory()

    if memory.total <= 0:
        return {
            "status": "unknown",
            "message": "Physical memory information unavailable."
        }

    available_percent = (
        memory.available / memory.total
    ) * 100

    if available_percent <= 5:
        status = "critical"
        message = "Very low available RAM. Memory pressure is critical."

    elif available_percent <= 10:
        status = "high"
        message = "Available RAM is low. Monitor memory consumption."

    elif available_percent <= 20:
        status = "moderate"
        message = "Available RAM is decreasing."

    else:
        status = "normal"
        message = "Available RAM is within a normal range."

    return {
        "status": status,
        "available_percent": round(available_percent, 2),
        "message": message
    }


def get_memory_analysis():
    """Generate a combined memory analysis report."""

    start_time = time.perf_counter()

    try:
        physical_memory = get_physical_memory_info()
        virtual_memory = get_virtual_memory_info()
        memory_pressure = get_memory_pressure()

        return {
            "success": True,
            "physical_memory": physical_memory,
            "virtual_memory": virtual_memory,
            "memory_pressure": memory_pressure,
            "execution_time_seconds": round(
                time.perf_counter() - start_time, 4
            )
        }

    except (psutil.Error, OSError) as error:

        return {
            "success": False,
            "error": str(error),
            "execution_time_seconds": round(
                time.perf_counter() - start_time, 4
            )
        }


if __name__ == "__main__":

    print("\n===== INTELLIOS MEMORY ANALYSIS =====")

    print("\n--- Physical Memory ---")
    print(get_physical_memory_info())

    print("\n--- Virtual Memory / Pagefile ---")
    print(get_virtual_memory_info())

    print("\n--- Memory Pressure ---")
    print(get_memory_pressure())

    print("\n--- Complete Memory Analysis ---")
    print(get_memory_analysis())

    print("\n===== MEMORY ANALYSIS TEST COMPLETED =====")
