
import time
from datetime import datetime

import psutil


def monitor_memory(
    sample_count=5,
    interval=1.0,
    high_usage_threshold=85.0
):
    """
    Monitor system RAM through repeated samples.

    Args:
        sample_count (int): Number of memory samples.
        interval (float): Time gap between samples in seconds.
        high_usage_threshold (float): RAM usage alert threshold.

    Returns:
        dict: Memory samples, trends and monitoring summary.
    """

    # 1. Validate sample count
    if (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or not 2 <= sample_count <= 100
    ):
        return {
            "success": False,
            "error": "sample_count must be an integer between 2 and 100."
        }

    # 2. Validate interval
    if (
        isinstance(interval, bool)
        or not isinstance(interval, (int, float))
        or not 0.1 <= interval <= 60
    ):
        return {
            "success": False,
            "error": "interval must be between 0.1 and 60 seconds."
        }

    # 3. Validate high usage threshold
    if (
        isinstance(high_usage_threshold, bool)
        or not isinstance(high_usage_threshold, (int, float))
        or not 1 <= high_usage_threshold <= 100
    ):
        return {
            "success": False,
            "error": "Threshold must be between 1 and 100."
        }

    samples = []
    start_time = time.perf_counter()

    try:
        # 4. Collect repeated RAM samples
        for sample_number in range(1, sample_count + 1):

            memory = psutil.virtual_memory()

            sample = {
                "sample_number": sample_number,
                "timestamp": datetime.now().astimezone().isoformat(
                    timespec="seconds"
                ),
                "total_gb": round(memory.total / (1024 ** 3), 2),
                "used_gb": round(memory.used / (1024 ** 3), 2),
                "available_gb": round(
                    memory.available / (1024 ** 3), 2
                ),
                "usage_percent": round(memory.percent, 2)
            }

            samples.append(sample)

            # Wait between samples, not after the last sample
            if sample_number < sample_count:
                time.sleep(interval)

        # 5. Calculate memory statistics
        usage_values = [
            sample["usage_percent"] for sample in samples
        ]

        used_values = [
            sample["used_gb"] for sample in samples
        ]

        average_usage = sum(usage_values) / len(usage_values)

        maximum_usage = max(usage_values)
        minimum_usage = min(usage_values)

        # 6. Calculate observed memory change
        memory_change = round(
            used_values[-1] - used_values[0], 2
        )

        # 7. Determine observed trend
        if memory_change > 0.05:
            trend = "increasing"
        elif memory_change < -0.05:
            trend = "decreasing"
        else:
            trend = "stable"

        # 8. Detect high memory usage
        high_usage_samples = [
            sample for sample in samples
            if sample["usage_percent"] >= high_usage_threshold
        ]

        high_usage_detected = len(high_usage_samples) > 0

        # 9. Calculate execution time
        execution_time = round(
            time.perf_counter() - start_time, 3
        )

        return {
            "success": True,
            "sample_count": len(samples),
            "sampling_interval_seconds": interval,
            "samples": samples,

            "summary": {
                "average_usage_percent": round(
                    average_usage, 2
                ),
                "maximum_usage_percent": maximum_usage,
                "minimum_usage_percent": minimum_usage,
                "memory_change_gb": memory_change,
                "memory_trend": trend,
                "high_usage_threshold": high_usage_threshold,
                "high_usage_detected": high_usage_detected,
                "high_usage_sample_count": len(
                    high_usage_samples
                )
            },

            "execution_time_seconds": execution_time
        }

    except (psutil.Error, OSError) as error:
        return {
            "success": False,
            "error": str(error),
            "samples_collected": len(samples),
            "samples": samples
        }
