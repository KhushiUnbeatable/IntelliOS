
import psutil


def get_process_info():

    processes = []

    for process in psutil.process_iter(
        attrs=["pid", "name", "username", "status", "memory_info"],
        ad_value=None
    ):

        try:
            info = process.info

            memory = info.get("memory_info")

            memory_mb = (
                round(memory.rss / (1024 ** 2), 2)
                if memory is not None else 0
            )

            process_data = {
                "pid": info["pid"],
                "name": info["name"],
                "username": info["username"],
                "status": info["status"],
                "memory_mb": memory_mb
            }

            processes.append(process_data)

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):
            continue

    return processes


if __name__ == "__main__":

    print("\n===== INTELLIOS PROCESS MONITORING =====")

    all_processes = get_process_info()

    print("\nTotal Processes Detected:", len(all_processes))

    # Sort processes by RAM consumption
    all_processes.sort(
        key=lambda x: x["memory_mb"],
        reverse=True
    )

    print("\n===== TOP 15 RAM CONSUMING PROCESSES =====")

    for process in all_processes[:15]:

        print("\nPID:", process["pid"])
        print("Name:", process["name"])
        print("Username:", process["username"])
        print("Status:", process["status"])
        print("Memory (MB):", process["memory_mb"])

    print("\n===== PROCESS MONITORING COMPLETED =====")
