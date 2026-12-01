
import psutil


def get_basic_process_info(process):

    with process.oneshot():
        return process.as_dict(
            attrs=[
                "pid",
                "name",
                "ppid",
                "username",
                "status"
            ],
            ad_value=None
        )


def build_process_tree(process, visited=None):

    if visited is None:
        visited = set()

    try:
        process_info = get_basic_process_info(process)

        pid = process_info["pid"]

        if pid in visited:
            return {
                **process_info,
                "children": []
            }

        visited.add(pid)

        child_nodes = []

        try:
            child_processes = process.children(recursive=False)

            for child in child_processes:

                try:
                    child_node = build_process_tree(
                        child,
                        visited
                    )

                    if child_node is not None:
                        child_nodes.append(child_node)

                except psutil.Error:
                    continue

        except psutil.Error:
            pass

        return {
            **process_info,
            "children": child_nodes
        }

    except psutil.NoSuchProcess:
        return None

    except psutil.AccessDenied:
        return {
            "pid": process.pid,
            "error": "Access denied",
            "children": []
        }


def count_descendants(node):

    if node is None:
        return 0

    children = node.get("children", [])

    return len(children) + sum(
        count_descendants(child)
        for child in children
    )


def get_process_tree(pid):

    try:
        pid = int(pid)

        if pid <= 0:
            return {"error": "PID must be a positive integer."}

        process = psutil.Process(pid)

        # Get target process details
        process_info = get_basic_process_info(process)

        # Get parent process
        parent = process.parent()

        if parent is not None:
            try:
                parent_info = get_basic_process_info(parent)

            except psutil.AccessDenied:
                parent_info = {
                    "pid": parent.pid,
                    "error": "Access denied"
                }

        else:
            parent_info = None

        # Build complete child hierarchy
        tree = build_process_tree(process)

        if tree is None:
            return {"error": "Process no longer exists."}

        return {
            "process": process_info,
            "parent": parent_info,
            "children": tree.get("children", []),
            "direct_child_count": len(
                tree.get("children", [])
            ),
            "total_descendant_count": count_descendants(tree),
            "tree": tree
        }

    except ValueError:
        return {"error": "Invalid PID. Enter a valid integer."}

    except psutil.NoSuchProcess:
        return {"error": "Process does not exist."}

    except psutil.AccessDenied:
        return {"error": "Access denied for this process."}


def print_process_tree(node, level=0):

    if node is None:
        return

    indent = "    " * level

    print(
        f"{indent}|-- "
        f"{node.get('name', 'Unknown')} "
        f"(PID: {node.get('pid')})"
    )

    for child in node.get("children", []):
        print_process_tree(child, level + 1)


if __name__ == "__main__":

    current_pid = psutil.Process().pid

    print("\n===== INTELLIOS PROCESS TREE =====")
    print("Testing PID:", current_pid)

    result = get_process_tree(current_pid)

    if "error" in result:
        print("Error:", result["error"])

    else:

        print("\n--- Target Process ---")
        print(result["process"])

        print("\n--- Parent Process ---")
        print(result["parent"])

        print("\n--- Child Process Tree ---")
        print_process_tree(result["tree"])

        print("\nDirect Children:",
              result["direct_child_count"])

        print("Total Descendants:",
              result["total_descendant_count"])

    print("\n===== PROCESS TREE COMPLETED =====")
