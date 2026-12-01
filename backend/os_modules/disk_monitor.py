
import psutil


def get_disk_info():
    disk_info = []

    partitions = psutil.disk_partitions(
        all=False
    )

    for partition in partitions:
        try:
            usage = psutil.disk_usage(partition.mountpoint)

            disk_data = {
                "device": partition.device,
                "mountpoint": partition.mountpoint,
                "filesystem": partition.fstype,
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "used_gb": round(usage.used / (1024 ** 3), 2),
                "free_gb": round(usage.free / (1024 ** 3), 2),
                "usage_percent": usage.percent
            }

            disk_info.append(disk_data)

        except (PermissionError, OSError):
            continue

    return disk_info


if __name__ == "__main__":

    print("\n===== INTELLIOS DISK MONITORING =====")

    disks = get_disk_info()

    for disk in disks:
        print("\nDrive:", disk["device"])
        print("Mount Point:", disk["mountpoint"])
        print("File System:", disk["filesystem"])
        print("Total Storage (GB):", disk["total_gb"])
        print("Used Storage (GB):", disk["used_gb"])
        print("Free Storage (GB):", disk["free_gb"])
        print("Usage Percentage:", disk["usage_percent"], "%")
