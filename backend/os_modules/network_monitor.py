
import psutil


def get_network_info():

    network_info = []

    interfaces = psutil.net_if_stats()
    counters = psutil.net_io_counters(pernic=True)

    for name, stats in interfaces.items():

        io = counters.get(name)

        if io is None:
            continue

        network_data = {
            "interface": name,
            "is_up": stats.isup,
            "speed_mbps": stats.speed,
            "mtu": stats.mtu,
            "bytes_sent_mb": round(io.bytes_sent / (1024 ** 2), 2),
            "bytes_received_mb": round(io.bytes_recv / (1024 ** 2), 2),
            "packets_sent": io.packets_sent,
            "packets_received": io.packets_recv,
            "errors_in": io.errin,
            "errors_out": io.errout,
            "dropped_in": io.dropin,
            "dropped_out": io.dropout
        }

        network_info.append(network_data)

    return network_info


if __name__ == "__main__":

    print("\n===== INTELLIOS NETWORK MONITORING =====")

    networks = get_network_info()

    if not networks:
        print("No network interfaces detected.")

    for network in networks:

        print("\nInterface:", network["interface"])
        print("Status:", "Connected" if network["is_up"] else "Disconnected")
        print("Speed (Mbps):", network["speed_mbps"])
        print("MTU:", network["mtu"])

        print("Data Sent (MB):", network["bytes_sent_mb"])
        print("Data Received (MB):", network["bytes_received_mb"])

        print("Packets Sent:", network["packets_sent"])
        print("Packets Received:", network["packets_received"])

        print("Incoming Errors:", network["errors_in"])
        print("Outgoing Errors:", network["errors_out"])

        print("Incoming Dropped:", network["dropped_in"])
        print("Outgoing Dropped:", network["dropped_out"])
