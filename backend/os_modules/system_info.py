
import platform
import psutil
import socket


def get_system_info():
    """Collect basic operating system and hardware information."""

    memory = psutil.virtual_memory()

    system_info = {
        "operating_system": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "hostname": socket.gethostname(),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
        "cpu_physical_cores": psutil.cpu_count(logical=False),
        "total_ram_gb": round(
            memory.total / (1024 ** 3), 2
        ),
    }

    return system_info


if __name__ == "__main__":
    information = get_system_info()

    print("\n========== IntelliOS System Information ==========\n")

    for key, value in information.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    print("\n==================================================")
