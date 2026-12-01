
from backend.os_modules.system_info import get_system_info
from backend.os_modules.cpu_monitor import get_cpu_info
from backend.os_modules.memory_monitor import get_memory_info
from backend.os_modules.disk_monitor import get_disk_info
from backend.os_modules.network_monitor import get_network_info
from backend.os_modules.process_monitor import get_process_info


def get_complete_system_info():

    print("\n========== INTELLIOS SYSTEM MONITOR ==========")

    # 1. System Information
    print("\n--- SYSTEM INFORMATION ---")
    system = get_system_info()
    print(system)

    # 2. CPU Information
    print("\n--- CPU MONITORING ---")
    cpu = get_cpu_info()
    print(cpu)

    # 3. Memory Information
    print("\n--- MEMORY MONITORING ---")
    memory = get_memory_info()
    print(memory)

    # 4. Disk Information
    print("\n--- DISK MONITORING ---")
    disks = get_disk_info()
    for disk in disks:
        print(disk)

    # 5. Network Information
    print("\n--- NETWORK MONITORING ---")
    networks = get_network_info()
    for network in networks:
        print(network)

    # 6. Process Information
    print("\n--- PROCESS MONITORING ---")
    processes = get_process_info()

    print("Total Processes:", len(processes))

    top_processes = sorted(
        processes,
        key=lambda x: x["memory_mb"],
        reverse=True
    )[:15]

    print("\nTop 15 RAM Consuming Processes:")
    for process in top_processes:
        print(process)

    print("\n========== MONITORING COMPLETED ==========")

    return {
        "system": system,
        "cpu": cpu,
        "memory": memory,
        "disks": disks,
        "networks": networks,
        "processes": processes
    }


if __name__ == "__main__":
    get_complete_system_info()
