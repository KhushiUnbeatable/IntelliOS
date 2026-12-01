
import psutil


def get_memory_info():
    """Collect RAM usage and memory statistics."""

    memory = psutil.virtual_memory()

    memory_info = {
        "total_ram_gb": round(memory.total / (1024 ** 3), 2),
        "used_ram_gb": round(memory.used / (1024 ** 3), 2),
        "available_ram_gb": round(memory.available / (1024 ** 3), 2),
        "usage_percent": memory.percent,
        "free_ram_gb": round(memory.free / (1024 ** 3), 2),
    }

    # Optional platform-specific memory statistics
    memory_info["cached_ram_gb"] = (
        round(memory.cached / (1024 ** 3), 2)
        if hasattr(memory, "cached") else None
    )

    memory_info["buffers_ram_gb"] = (
        round(memory.buffers / (1024 ** 3), 2)
        if hasattr(memory, "buffers") else None
    )

    return memory_info


if __name__ == "__main__":
    print("\n========== IntelliOS Memory Monitoring ==========\n")

    information = get_memory_info()

    for key, value in information.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    print("\n=================================================\n")
