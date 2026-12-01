
import platform
import subprocess
import json
import time


def get_service_dependencies(service_name, timeout=15):
    """
    Retrieve Windows service metadata and dependencies.
    Uses PowerShell Get-Service.
    Read-only operation.
    """

    start_time = time.perf_counter()

    result = {
        "success": False,
        "platform": platform.system(),
        "service_name": service_name,
        "service": {},
        "dependencies": [],
        "dependent_services": [],
        "errors": [],
        "execution_time_seconds": 0.0,
        "read_only": True
    }

    try:
        if platform.system() != "Windows":
            result["errors"].append(
                "This module supports Windows only."
            )
            return result

        if not isinstance(service_name, str) or not service_name.strip():
            result["errors"].append(
                "service_name must be a non-empty string."
            )
            return result

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, int)
            or not 1 <= timeout <= 60
        ):
            result["errors"].append(
                "timeout must be an integer between 1 and 60."
            )
            return result

        # PowerShell receives the service name through an environment
        # variable to avoid injecting user input into the script.
        script = r"""
$name = $env:INTELLIOS_SERVICE_NAME

$service = Get-Service -Name $name -ErrorAction Stop

$dependencies = @(
    $service.ServicesDependedOn | ForEach-Object {
        @{
            name = $_.Name
            display_name = $_.DisplayName
            status = [string]$_.Status
        }
    }
)

$dependentServices = @(
    $service.DependentServices | ForEach-Object {
        @{
            name = $_.Name
            display_name = $_.DisplayName
            status = [string]$_.Status
        }
    }
)

$wmi = Get-CimInstance Win32_Service `
    -Filter "Name='$($service.Name.Replace("'", "''"))'" `
    -ErrorAction SilentlyContinue

$output = @{
    name = $service.Name
    display_name = $service.DisplayName
    status = [string]$service.Status
    dependencies = $dependencies
    dependent_services = $dependentServices
    start_type = if ($wmi) { $wmi.StartMode } else { $null }
    process_id = if ($wmi) { $wmi.ProcessId } else { $null }
    username = if ($wmi) { $wmi.StartName } else { $null }
    binary_path = if ($wmi) { $wmi.PathName } else { $null }
    description = if ($wmi) { $wmi.Description } else { $null }
}

$output | ConvertTo-Json -Depth 5 -Compress
"""

        process = subprocess.run(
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
            env={
                **__import__("os").environ,
                "INTELLIOS_SERVICE_NAME": service_name.strip()
            },
            creationflags=getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0
            )
        )

        if process.returncode != 0:
            message = process.stderr.strip() or "PowerShell query failed."
            result["errors"].append(message)
            return result

        output = json.loads(process.stdout)

        result["service"] = {
            key: output.get(key)
            for key in (
                "name",
                "display_name",
                "status",
                "start_type",
                "process_id",
                "username",
                "binary_path",
                "description"
            )
        }

        result["dependencies"] = output.get("dependencies") or []
        result["dependent_services"] = (
            output.get("dependent_services") or []
        )

        result["success"] = True

    except subprocess.TimeoutExpired:
        result["errors"].append(
            "Service metadata query timed out."
        )

    except json.JSONDecodeError as exc:
        result["errors"].append(
            f"Invalid PowerShell JSON output: {exc}"
        )

    except FileNotFoundError:
        result["errors"].append(
            "PowerShell executable was not found."
        )

    except Exception as exc:
        result["errors"].append(
            f"{type(exc).__name__}: {exc}"
        )

    finally:
        result["execution_time_seconds"] = round(
            time.perf_counter() - start_time, 3
        )

    return result
