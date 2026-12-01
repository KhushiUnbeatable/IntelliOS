
import psutil
from datetime import datetime


SENSITIVE_KEYWORDS = (
    "password",
    "passwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "access_key",
    "credential"
)


def sanitize_command_line(command_line):
    """
    Redact potentially sensitive command-line arguments.
    """

    if not command_line:
        return []

    sanitized = []
    redact_next = False

    for argument in command_line:

        argument_lower = argument.lower()

        if redact_next:
            sanitized.append("[REDACTED]")
            redact_next = False
            continue

        if any(
            keyword in argument_lower
            for keyword in SENSITIVE_KEYWORDS
        ):

            if "=" in argument:
                key = argument.split("=", 1)[0]
                sanitized.append(key + "=[REDACTED]")
            else:
                sanitized.append(argument)
                redact_next = True

            continue

        sanitized.append(argument)

    return sanitized


def get_parent_process_details(parent_pid):
    """
    Retrieve basic information about the parent process.
    """

    try:

        parent = psutil.Process(int(parent_pid))

        with parent.oneshot():

            return {
                "pid": parent.pid,
                "name": parent.name(),
                "exe": parent.exe(),
                "status": parent.status()
            }

    except (ValueError, psutil.NoSuchProcess):
        return None

    except psutil.AccessDenied:
        return {
            "pid": parent_pid,
            "error": "Access denied"
        }


def get_process_details(pid):

    try:

        pid = int(pid)
        process = psutil.Process(pid)

        with process.oneshot():

            details = process.as_dict(
                attrs=[
                    "pid",
                    "name",
                    "ppid",
                    "username",
                    "status",
                    "exe",
                    "create_time",
                    "cpu_times",
                    "memory_info",
                    "memory_percent",
                    "num_threads",
                    "cmdline"
                ],
                ad_value=None
            )

        # Extract command line separately.
        command_line = details.pop("cmdline", None)

        details["command_line"] = sanitize_command_line(
            command_line
        )

        # Extract memory information.
        memory = details.pop("memory_info", None)
        cpu = details.pop("cpu_times", None)

        if memory is not None:

            details["memory_rss_mb"] = round(
                memory.rss / (1024 ** 2), 2
            )

            details["memory_vms_mb"] = round(
                memory.vms / (1024 ** 2), 2
            )

        else:

            details["memory_rss_mb"] = None
            details["memory_vms_mb"] = None

        # Extract CPU time.
        if cpu is not None:

            details["cpu_user_seconds"] = cpu.user
            details["cpu_system_seconds"] = cpu.system

        # Format process creation time.
        created = details.get("create_time")

        if created is not None:

            details["creation_time"] = datetime.fromtimestamp(
                created
            ).strftime("%Y-%m-%d %H:%M:%S")

        # Inspect parent process.
        parent_pid = details.get("ppid")

        details["parent_process"] = (
            get_parent_process_details(parent_pid)
            if parent_pid is not None
            else None
        )

        return details

    except ValueError:

        return {
            "error": "Invalid PID. Enter a valid integer."
        }

    except psutil.NoSuchProcess:

        return {
            "error": "Process does not exist."
        }

    except psutil.AccessDenied:

        return {
            "error": "Access denied for this process."
        }


if __name__ == "__main__":

    current_pid = psutil.Process().pid

    print("\n===== INTELLIOS PROCESS INSPECTION =====")

    print("Testing current Python process PID:", current_pid)

    result = get_process_details(current_pid)

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\n===== PROCESS INSPECTION COMPLETED =====")
