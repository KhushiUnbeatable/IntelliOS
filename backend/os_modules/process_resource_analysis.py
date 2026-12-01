
import psutil
import time


def get_logical_cpu_count():
    return psutil.cpu_count(logical=True) or 1


def get_process_resource_usage(pid, sample_interval=0.5):

    try:
        pid = int(pid)
        sample_interval = float(sample_interval)

        if pid <= 0:
            return {"error": "PID must be positive."}

        if sample_interval <= 0:
            return {"error": "Sample interval must be positive."}

        process = psutil.Process(pid)

        process.cpu_percent(interval=None)
        time.sleep(sample_interval)

        with process.oneshot():

            raw_cpu = process.cpu_percent(interval=None)
            memory = process.memory_info()
            cpu_times = process.cpu_times()
            memory_percent = process.memory_percent()

            logical_cpus = get_logical_cpu_count()

            result = {
                "pid": process.pid,
                "name": process.name(),
                "cpu_percent_raw": round(raw_cpu, 2),
                "cpu_percent": round(
                    raw_cpu / logical_cpus, 2
                ),
                "logical_cpu_count": logical_cpus,
                "memory_rss_mb": round(
                    memory.rss / (1024 ** 2), 2
                ),
                "memory_vms_mb": round(
                    memory.vms / (1024 ** 2), 2
                ),
                "memory_percent": round(memory_percent, 2),
                "cpu_user_seconds": cpu_times.user,
                "cpu_system_seconds": cpu_times.system
            }

        return result

    except ValueError:
        return {"error": "Invalid PID or sample interval."}

    except psutil.NoSuchProcess:
        return {"error": "Process does not exist."}

    except psutil.AccessDenied:
        return {"error": "Access denied for this process."}

    except psutil.Error as error:
        return {"error": str(error)}


def get_top_cpu_processes(limit=15, sample_interval=0.5):

    try:
        limit = int(limit)
        sample_interval = float(sample_interval)

        if limit <= 0 or sample_interval <= 0:
            return {
                "error": "Limit and interval must be positive."
            }

        processes = []

        for process in psutil.process_iter():

            try:
                # Exclude Windows System Idle Process.
                if process.pid == 0:
                    continue

                process.cpu_percent(interval=None)
                processes.append(process)

            except psutil.Error:
                continue

        time.sleep(sample_interval)

        results = []
        logical_cpus = get_logical_cpu_count()

        for process in processes:

            try:
                with process.oneshot():

                    raw_cpu = process.cpu_percent(interval=None)

                    results.append({
                        "pid": process.pid,
                        "name": process.name(),
                        "cpu_percent_raw": round(raw_cpu, 2),
                        "cpu_percent": round(
                            raw_cpu / logical_cpus, 2
                        )
                    })

            except psutil.Error:
                continue

        results.sort(
            key=lambda item: item["cpu_percent"],
            reverse=True
        )

        return {
            "count": len(results),
            "logical_cpu_count": logical_cpus,
            "top_processes": results[:limit]
        }

    except (ValueError, TypeError):
        return {"error": "Invalid limit or sample interval."}

    except psutil.Error as error:
        return {"error": str(error)}


def get_top_memory_processes(limit=15):

    try:
        limit = int(limit)

        if limit <= 0:
            return {"error": "Limit must be positive."}

        results = []

        for process in psutil.process_iter(
            attrs=["pid", "name"],
            ad_value=None
        ):

            try:
                memory = process.memory_info()

                results.append({
                    "pid": process.pid,
                    "name": process.info["name"],
                    "memory_rss_mb": round(
                        memory.rss / (1024 ** 2), 2
                    )
                })

            except psutil.Error:
                continue

        results.sort(
            key=lambda item: item["memory_rss_mb"],
            reverse=True
        )

        return {
            "count": len(results),
            "top_processes": results[:limit]
        }

    except (ValueError, TypeError):
        return {"error": "Invalid limit."}

    except psutil.Error as error:
        return {"error": str(error)}


if __name__ == "__main__":

    current_pid = psutil.Process().pid

    print("\n===== INTELLIOS PROCESS RESOURCE ANALYSIS =====")

    print("\nLogical CPU Count:", get_logical_cpu_count())

    print("\n--- Current Process Resource Usage ---")

    usage = get_process_resource_usage(current_pid)

    for key, value in usage.items():
        print(f"{key}: {value}")

    print("\n--- Top CPU Processes ---")

    cpu_result = get_top_cpu_processes(limit=5)

    if "error" in cpu_result:
        print(cpu_result["error"])

    else:
        print("Processes Found:", cpu_result["count"])

        for process in cpu_result["top_processes"]:
            print(process)

    print("\n--- Top Memory Processes ---")

    memory_result = get_top_memory_processes(limit=5)

    if "error" in memory_result:
        print(memory_result["error"])

    else:
        print("Processes Found:", memory_result["count"])

        for process in memory_result["top_processes"]:
            print(process)

    print("\n===== RESOURCE ANALYSIS COMPLETED =====")
