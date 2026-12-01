
import psutil


def search_processes(query):

    if query is None or not str(query).strip():
        return {
            "error": "Please enter a process name or PID.",
            "results": []
        }

    query = str(query).strip()
    results = []

    # Numeric query means exact PID search.
    search_by_pid = query.isdigit()

    try:
        for process in psutil.process_iter(
            attrs=["pid", "name", "username", "status"],
            ad_value=None
        ):

            info = process.info

            if search_by_pid:
                matched = info["pid"] == int(query)

            else:
                process_name = info["name"] or ""
                matched = query.lower() in process_name.lower()

            if matched:
                results.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "username": info["username"],
                    "status": info["status"]
                })

    except psutil.Error as error:
        return {
            "error": str(error),
            "results": []
        }

    return {
        "query": query,
        "search_type": "PID" if search_by_pid else "Name",
        "count": len(results),
        "results": results
    }


if __name__ == "__main__":

    print("\n===== INTELLIOS PROCESS SEARCH =====")

    # Test 1: Search by process name
    print("\n--- Search by Name: python ---")

    name_result = search_processes("python")

    print("Total Matches:", name_result.get("count", 0))

    for process in name_result.get("results", [])[:10]:
        print(process)

    # Test 2: Search by current Python process PID
    current_pid = psutil.Process().pid

    print("\n--- Search by PID:", current_pid, "---")

    pid_result = search_processes(current_pid)

    print("Total Matches:", pid_result.get("count", 0))

    for process in pid_result.get("results", []):
        print(process)

    print("\n===== PROCESS SEARCH COMPLETED =====")
