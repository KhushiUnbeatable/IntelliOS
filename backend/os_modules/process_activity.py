
import psutil


def get_process_activity(pid):
    """
    Collect read-only activity information for a process.
    """

    try:
        pid = int(pid)

        if pid <= 0:
            return {"error": "PID must be positive."}

        process = psutil.Process(pid)

        with process.oneshot():

            # Basic process information
            activity = {
                "pid": process.pid,
                "name": process.name(),
                "status": process.status(),
                "num_threads": process.num_threads()
            }

            # Open files
            try:
                open_files = process.open_files()

                activity["open_files"] = [
                    file.path for file in open_files[:20]
                ]

                activity["open_files_count"] = len(open_files)

            except psutil.AccessDenied:
                activity["open_files"] = None
                activity["open_files_error"] = "Access denied"

            # Network connections
            try:
                connections = process.net_connections()

                activity["network_connections"] = [
                    {
                        "family": str(connection.family),
                        "type": str(connection.type),
                        "status": connection.status,
                        "local_address": (
                            str(connection.laddr)
                            if connection.laddr else None
                        ),
                        "remote_address": (
                            str(connection.raddr)
                            if connection.raddr else None
                        )
                    }
                    for connection in connections[:20]
                ]

                activity["network_connections_count"] = len(
                    connections
                )

            except psutil.AccessDenied:
                activity["network_connections"] = None
                activity["network_connections_error"] = (
                    "Access denied"
                )

            # Child processes
            try:
                children = process.children(recursive=False)

                activity["child_processes"] = [
                    {
                        "pid": child.pid,
                        "name": child.name()
                    }
                    for child in children[:20]
                ]

                activity["child_processes_count"] = len(children)

            except psutil.AccessDenied:
                activity["child_processes"] = None
                activity["child_processes_error"] = (
                    "Access denied"
                )

        return activity

    except ValueError:
        return {"error": "Invalid PID."}

    except psutil.NoSuchProcess:
        return {"error": "Process does not exist."}

    except psutil.AccessDenied:
        return {"error": "Access denied for this process."}

    except psutil.Error as error:
        return {"error": str(error)}


if __name__ == "__main__":

    current_pid = psutil.Process().pid

    print("\n===== INTELLIOS PROCESS ACTIVITY =====")
    print("Testing PID:", current_pid)

    result = get_process_activity(current_pid)

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\n===== ACTIVITY INSPECTION COMPLETED =====")
