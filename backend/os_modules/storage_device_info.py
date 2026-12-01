
import json
import platform
import subprocess
import time

import psutil


def _bytes_to_gb(value):
    return round(value / (1024 ** 3), 2)


def _get_physical_disk_info(timeout=10):
    """
    Retrieve physical disk information on Windows.
    Uses a read-only PowerShell command.
    """

    if platform.system() != "Windows":
        return {
            "available": False,
            "reason": "Physical disk details are currently supported only on Windows."
        }

    script = (
        "Get-PhysicalDisk -ErrorAction Stop | "
        "Select-Object FriendlyName, MediaType, BusType, "
        "HealthStatus, OperationalStatus, Size | "
        "ConvertTo-Json -Compress"
    )

    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                script
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False
        )

        if result.returncode != 0:
            return {
                "available": False,
                "reason": result.stderr.strip() or "PowerShell command failed."
            }

        output = result.stdout.strip()

        if not output:
            return {
                "available": True,
                "disks": [],
                "disk_count": 0
            }

        data = json.loads(output)

        if isinstance(data, dict):
            data = [data]

        disks = []

        for disk in data:

            size = disk.get("Size")

            disks.append({
                "name": disk.get("FriendlyName"),
                "media_type": disk.get("MediaType"),
                "bus_type": disk.get("BusType"),
                "health_status": disk.get("HealthStatus"),
                "operational_status": disk.get("OperationalStatus"),
                "size_bytes": int(size) if size is not None else None,
                "size_gb": _bytes_to_gb(int(size)) if size is not None else None
            })

        return {
            "available": True,
            "disks": disks,
            "disk_count": len(disks)
        }

    except subprocess.TimeoutExpired:
        return {
            "available": False,
            "reason": "Physical disk query timed out."
        }

    except FileNotFoundError:
        return {
            "available": False,
            "reason": "PowerShell executable was not found."
        }

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        return {
            "available": False,
            "reason": f"Unable to parse physical disk information: {error}"
        }

    except Exception as error:
        return {
            "available": False,
            "reason": str(error)
        }


def get_storage_device_info(include_physical_disks=True):
    """
    Collect mounted storage volume and physical disk information.

    Read-only:
    - Does not format drives.
    - Does not modify partitions.
    - Does not modify storage settings.
    """

    start_time = time.perf_counter()

    if not isinstance(include_physical_disks, bool):
        return {
            "success": False,
            "error": "include_physical_disks must be a boolean."
        }

    try:
        partitions = psutil.disk_partitions(all=False)

        storage_volumes = []
        skipped_volumes = []

        seen_mountpoints = set()

        for partition in partitions:

            mountpoint = partition.mountpoint

            if mountpoint in seen_mountpoints:
                continue

            seen_mountpoints.add(mountpoint)

            try:
                usage = psutil.disk_usage(mountpoint)

                volume = {
                    "device": partition.device,
                    "mountpoint": mountpoint,
                    "filesystem": partition.fstype,
                    "options": partition.opts,

                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,

                    "total_gb": _bytes_to_gb(usage.total),
                    "used_gb": _bytes_to_gb(usage.used),
                    "free_gb": _bytes_to_gb(usage.free),

                    "usage_percent": usage.percent
                }

                storage_volumes.append(volume)

            except (OSError, PermissionError, psutil.Error) as error:

                skipped_volumes.append({
                    "mountpoint": mountpoint,
                    "reason": str(error)
                })

        physical_info = None

        if include_physical_disks:
            physical_info = _get_physical_disk_info()

        elapsed = round(time.perf_counter() - start_time, 3)

        return {
            "success": True,

            "platform": platform.system(),

            "volume_count": len(storage_volumes),

            "storage_volumes": storage_volumes,

            "physical_disk_info": physical_info,

            "skipped_volumes": skipped_volumes,

            "skipped_count": len(skipped_volumes),

            "execution_time_seconds": elapsed,

            "action_taken": (
                "Read-only storage inspection. "
                "No partitions, drives or files were modified."
            )
        }

    except (psutil.Error, OSError) as error:
        return {
            "success": False,
            "error": f"Storage inspection failed: {error}"
        }

    except Exception as error:
        return {
            "success": False,
            "error": f"Unexpected error: {error}"
        }


if __name__ == "__main__":

    print("\n========== INTELLIOS STORAGE DEVICE INFORMATION ==========")

    result = get_storage_device_info()

    print("\nSuccess:", result.get("success"))

    if result.get("success"):

        print("Platform:", result["platform"])

        print("Detected Volumes:", result["volume_count"])

        print("\nSTORAGE VOLUME DETAILS:")

        for volume in result["storage_volumes"]:

            print("\nDevice:", volume["device"])
            print("Mount Point:", volume["mountpoint"])
            print("Filesystem:", volume["filesystem"])

            print("Total Storage:", volume["total_gb"], "GB")
            print("Used Storage:", volume["used_gb"], "GB")
            print("Free Storage:", volume["free_gb"], "GB")

            print("Usage:", volume["usage_percent"], "%")

        print("\nPHYSICAL DISK INFORMATION:")

        physical = result.get("physical_disk_info")

        if physical and physical.get("available"):

            print("Detected Physical Disks:", physical["disk_count"])

            for disk in physical["disks"]:

                print("\nName:", disk["name"])
                print("Media Type:", disk["media_type"])
                print("Bus Type:", disk["bus_type"])
                print("Health:", disk["health_status"])
                print("Operational Status:", disk["operational_status"])
                print("Size:", disk["size_gb"], "GB")

        else:
            print(
                "Physical disk details unavailable:",
                physical.get("reason") if physical else "Not requested."
            )

        print("\nSkipped Volumes:", result["skipped_count"])

        print("Execution Time:",
              result["execution_time_seconds"], "seconds")

        print("Action Taken:", result["action_taken"])

    else:
        print("Error:", result.get("error"))

    print("\n========== STORAGE DEVICE TEST COMPLETED ==========")
