
import time
import statistics

from backend.os_modules.disk_io_monitor import get_disk_io_info


def _calculate_statistics(values):
    """Calculate average and maximum for collected samples."""

    if not values:
        return {
            "average": None,
            "maximum": None,
            "samples": 0
        }

    return {
        "average": round(statistics.mean(values), 4),
        "maximum": round(max(values), 4),
        "samples": len(values)
    }


def _analyze_disk_samples(samples):
    """Analyze repeated disk activity samples."""

    metrics = [
        "read_mib_per_sec",
        "write_mib_per_sec",
        "read_operations_per_sec",
        "write_operations_per_sec"
    ]

    analysis = {}

    for metric in metrics:
        values = [
            sample[metric]
            for sample in samples
            if metric in sample and sample[metric] is not None
        ]

        analysis[metric] = _calculate_statistics(values)

    return analysis


def analyze_storage_performance(
    sample_count=3,
    sample_interval=1.0
):
    """
    Analyze storage performance through repeated disk I/O sampling.

    This is an observational performance analysis.
    It does not run artificial disk benchmarks or write test files.
    """

    if (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or not 2 <= sample_count <= 20
    ):
        return {
            "success": False,
            "error": "sample_count must be an integer between 2 and 20."
        }

    if (
        isinstance(sample_interval, bool)
        or not isinstance(sample_interval, (int, float))
        or not 0.1 <= sample_interval <= 60
    ):
        return {
            "success": False,
            "error": "sample_interval must be between 0.1 and 60 seconds."
        }

    start_time = time.perf_counter()

    system_samples = []
    disk_samples = {}
    errors = []

    for index in range(sample_count):

        result = get_disk_io_info(
            sample_interval=sample_interval,
            per_disk=True
        )

        if not result.get("success"):

            errors.append({
                "sample": index + 1,
                "error": result.get("error", "Unknown sampling error")
            })

            continue

        system_activity = result.get("system", {}).get("activity")

        if system_activity:
            system_samples.append(system_activity)

        for device, details in result.get("per_disk", {}).items():

            activity = details.get("activity")

            if activity is None:
                continue

            disk_samples.setdefault(device, []).append(activity)

    execution_time = round(time.perf_counter() - start_time, 3)

    if not system_samples:

        return {
            "success": False,
            "error": "No valid disk performance samples collected.",
            "errors": errors,
            "execution_time_seconds": execution_time
        }

    system_analysis = _analyze_disk_samples(system_samples)

    individual_disks = {}

    for device, samples in disk_samples.items():

        individual_disks[device] = {
            "valid_samples": len(samples),
            "performance": _analyze_disk_samples(samples)
        }

    return {
        "success": len(errors) == 0,

        "sampling": {
            "requested_samples": sample_count,
            "successful_samples": len(system_samples),
            "failed_samples": len(errors),
            "sample_interval_seconds": sample_interval
        },

        "system_performance": system_analysis,

        "individual_disks": individual_disks,

        "errors": errors,

        "execution_time_seconds": execution_time,

        "action_taken": (
            "Read-only performance monitoring. "
            "No benchmark files created and no storage data modified."
        )
    }


if __name__ == "__main__":

    print("\n========== INTELLIOS STORAGE PERFORMANCE ANALYSIS ==========")

    result = analyze_storage_performance(
        sample_count=3,
        sample_interval=1.0
    )

    print("\nSuccess:", result.get("success"))

    if "sampling" in result:

        print("\nSampling Information:")
        print(result["sampling"])

        print("\nSYSTEM PERFORMANCE:")

        for metric, values in result["system_performance"].items():

            print(f"\n{metric}")
            print("Average:", values["average"])
            print("Maximum:", values["maximum"])
            print("Valid Samples:", values["samples"])

        print("\nINDIVIDUAL DISK PERFORMANCE:")

        for device, details in result["individual_disks"].items():

            print("\nDisk:", device)
            print("Valid Samples:", details["valid_samples"])

            for metric, values in details["performance"].items():

                print(metric)
                print("Average:", values["average"])
                print("Maximum:", values["maximum"])

        print("\nSampling Errors:", result["errors"])

    else:
        print("Error:", result.get("error"))

    print("\nExecution Time:",
          result.get("execution_time_seconds"))

    print("Action Taken:", result.get("action_taken"))

    print("\n========== PERFORMANCE ANALYSIS COMPLETED ==========")
