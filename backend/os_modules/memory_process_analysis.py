import psutil


def bytes_to_mb(value):
    """Convert bytes into MB."""
    return round(value / (1024 * 1024), 2)


def bytes_to_gb(value):
    """Convert bytes into GB."""
    return round(value / (1024 * 1024 * 1024), 2)


def get_process_memory_usage(pid):
    """
    Get memory usage details of a specific process.
    """

    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return {
            "success": False,
            "error": "PID must be a positive integer."
        }

    try:
        process = psutil.Process(pid)

        with process.oneshot():
            name = process.name()
            username = process.username()
            memory = process.memory_info()

        total_ram = psutil.virtual_memory().total

        return {
            "success": True,
            "pid": pid,
            "name": name,
            "username": username,
            "rss_mb": bytes_to_mb(memory.rss),
            "vms_mb": bytes_to_mb(memory.vms),
            "memory_percent": round(
                (memory.rss / total_ram) * 100, 2
            )
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "error": "Process does not exist."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "error": "Access denied for this process."
        }

    except psutil.ZombieProcess:
        return {
            "success": False,
            "error": "Process is in zombie state."
        }

    except (psutil.Error, OSError) as error:
        return {
            "success": False,
            "error": str(error)
        }


def get_top_memory_processes(limit=10):
    """
    Get the processes consuming the most physical RAM.
    """

    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        return {
            "success": False,
            "error": "Limit must be a positive integer."
        }

    try:
        total_ram = psutil.virtual_memory().total

        process_list = []
        inaccessible_count = 0
        skipped_count = 0

        for process in psutil.process_iter(
            attrs=["pid", "name", "username", "memory_info"]
        ):

            try:
                info = process.info
                memory = info.get("memory_info")

                if memory is None:
                    inaccessible_count += 1
                    continue

                record = {
                    "pid": info["pid"],
                    "name": info["name"] or "Unknown",
                    "username": info["username"],
                    "rss_mb": bytes_to_mb(memory.rss),
                    "vms_mb": bytes_to_mb(memory.vms),
                    "memory_percent": round(
                        (memory.rss / total_ram) * 100, 2
                    )
                }

                process_list.append(record)

            except psutil.AccessDenied:
                inaccessible_count += 1

            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                skipped_count += 1

            except (psutil.Error, OSError):
                skipped_count += 1

        # Highest RAM-consuming process first.
        process_list.sort(
            key=lambda process: process["rss_mb"],
            reverse=True
        )

        top_processes = process_list[:limit]

        return {
            "success": True,
            "total_processes_scanned": len(process_list),
            "inaccessible_processes": inaccessible_count,
            "skipped_processes": skipped_count,
            "total_ram_gb": bytes_to_gb(total_ram),
            "requested_limit": limit,
            "returned_processes": len(top_processes),
            "top_processes": top_processes
        }

    except (psutil.Error, OSError) as error:
        return {
            "success": False,
            "error": str(error)
        }