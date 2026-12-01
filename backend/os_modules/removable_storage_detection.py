
import json
import platform
import shutil
import subprocess
import time


def _empty_result():
    return {
        "success": False,
        "platform": platform.system(),
        "removable_volume_count": 0,
        "usb_physical_disk_count": 0,
        "removable_volumes": [],
        "usb_physical_disks": [],
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }


def detect_removable_storage(timeout=30):
    """
    Detect removable volumes and USB/removable physical disks.

    Read-only operation:
    - Does not eject or disconnect devices.
    - Does not modify disks or files.
    - Does not assume fixed drive letters.
    """

    start_time = time.perf_counter()
    result = _empty_result()

    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
        result["errors"].append("timeout must be a positive number.")
        return result

    if timeout <= 0:
        result["errors"].append("timeout must be greater than zero.")
        return result

    if platform.system() != "Windows":
        result["errors"].append(
            "Physical removable storage detection is currently supported only on Windows."
        )
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )
        return result

    powershell = shutil.which("powershell.exe") or shutil.which("powershell")

    if not powershell:
        result["errors"].append("PowerShell executable was not found.")
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )
        return result

    script = r'''
$errors = @()
$volumes = @()
$disks = @()

try {
    $logicalDisks = @(
        Get-CimInstance -ClassName Win32_LogicalDisk `
            -Filter "DriveType = 2" -ErrorAction Stop
    )

    foreach ($volume in $logicalDisks) {
        $volumes += [PSCustomObject]@{
            device_id = $volume.DeviceID
            volume_name = $volume.VolumeName
            file_system = $volume.FileSystem
            size_bytes = $volume.Size
            free_bytes = $volume.FreeSpace
            drive_type = [int]$volume.DriveType
            detection_method = "Win32_LogicalDisk"
        }
    }
}
catch {
    $errors += "Removable volume detection: $($_.Exception.Message)"
}

try {
    $physicalDisks = @(Get-Disk -ErrorAction Stop)

    foreach ($disk in $physicalDisks) {
        $isUsb = ([string]$disk.BusType -eq "USB")
        $isRemovable = ($disk.IsRemovable -eq $true)

        if ($isUsb -or $isRemovable) {
            $disks += [PSCustomObject]@{
                disk_number = $disk.Number
                friendly_name = $disk.FriendlyName
                serial_number = $disk.SerialNumber
                bus_type = [string]$disk.BusType
                is_removable = [bool]$disk.IsRemovable
                operational_status = @($disk.OperationalStatus | ForEach-Object { [string]$_ })
                health_status = [string]$disk.HealthStatus
                size_bytes = $disk.Size
            }
        }
    }
}
catch {
    $errors += "Physical disk detection: $($_.Exception.Message)"
}

$result = [PSCustomObject]@{
    removable_volumes = @($volumes)
    usb_physical_disks = @($disks)
    errors = @($errors)
}

ConvertTo-Json -InputObject $result -Depth 5 -Compress
'''

    try:
        completed = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                script
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            encoding="utf-8",
            errors="replace"
        )

        if completed.returncode != 0:
            error_message = completed.stderr.strip() or (
                f"PowerShell exited with code {completed.returncode}."
            )
            result["errors"].append(error_message)

        elif not completed.stdout.strip():
            result["errors"].append(
                "PowerShell returned an empty response."
            )

        else:
            data = json.loads(completed.stdout)

            result["removable_volumes"] = (
                data.get("removable_volumes") or []
            )
            result["usb_physical_disks"] = (
                data.get("usb_physical_disks") or []
            )
            result["errors"].extend(data.get("errors") or [])

            result["removable_volume_count"] = len(
                result["removable_volumes"]
            )
            result["usb_physical_disk_count"] = len(
                result["usb_physical_disks"]
            )

            # Detection is successful if at least one of the two
            # independent checks completed without an error.
            result["success"] = (
                len(result["errors"]) < 2
                or (
                    result["removable_volume_count"] >= 0
                    and result["usb_physical_disk_count"] >= 0
                    and not result["errors"]
                )
            )

            # If both detection methods failed, report failure.
            if len(result["errors"]) >= 2:
                result["success"] = False

    except subprocess.TimeoutExpired:
        result["errors"].append(
            f"Storage detection timed out after {timeout} seconds."
        )

    except json.JSONDecodeError:
        result["errors"].append(
            "Could not parse the PowerShell JSON response."
        )

    except Exception as exc:
        result["errors"].append(
            f"Unexpected detection error: {type(exc).__name__}: {exc}"
        )

    result["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    return result
