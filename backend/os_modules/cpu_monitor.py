
import psutil
import time


def get_cpu_info():
    """Collect CPU usage, core count, and frequency information."""

    # Measure CPU usage with low-latency 0.1s sampling
    overall_usage = psutil.cpu_percent(interval=0.1)

    # Measure usage for each logical CPU core
    per_core_usage = psutil.cpu_percent(
        interval=None,
        percpu=True
    )

    # Get CPU frequency information
    frequency = psutil.cpu_freq()

    cpu_info = {
        "overall_usage_percent": overall_usage,
        "logical_cores": psutil.cpu_count(logical=True),
        "physical_cores": psutil.cpu_count(logical=False),
        "per_core_usage_percent": per_core_usage,
        "current_frequency_mhz": (
            round(frequency.current, 2) if frequency else None
        ),
        "min_frequency_mhz": (
            round(frequency.min, 2)
            if frequency and frequency.min else None
        ),
        "max_frequency_mhz": (
            round(frequency.max, 2)
            if frequency and frequency.max else None
        ),
    }

    return cpu_info


if __name__ == "__main__":
    print("\n========== IntelliOS CPU Monitoring ==========\n")

    information = get_cpu_info()

    for key, value in information.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    print("\n===============================================\n")
