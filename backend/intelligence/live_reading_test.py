
"""
IntelliOS - Live Reading Integration Test

Tests fresh OS readings through the existing
Command Executor and Safety Manager.
"""

from backend.intelligence.command_executor import execute_command
from backend.intelligence.followup_response_generator import (
    generate_followup_response
)


TEST_COMMANDS = {
    "cpu_monitor": "Show my CPU usage",
    "memory_monitor": "Show my memory usage",
    "disk_monitor": "Show my disk usage"
}


def test_live_reading(intent, command):

    print("\n" + "=" * 55)
    print("Testing:", intent)
    print("=" * 55)

    # Execute through the existing safety-controlled executor.
    result = execute_command(command)
    if intent == "disk_monitor":
        print("\nDEBUG - Complete Disk Execution Result:")
        print(result)

    print("\nExecution status:", result.get("status"))
    print("Execution success:", result.get("success"))

    if not result.get("success"):
        print("Execution message:", result.get("message"))
        return

    # Generate response using the actual execution result.
    response = generate_followup_response(
        action="evaluate_metric",
        intent=intent,
        execution_result=result
    )

    print("\nFresh reading analysis:")
    print("IntelliOS:", response)


def main():

    print("=" * 55)
    print("INTELLIOS LIVE READING INTEGRATION TEST")
    print("=" * 55)

    for intent, command in TEST_COMMANDS.items():
        test_live_reading(intent, command)

    print("\nLive reading integration test completed.")


if __name__ == "__main__":
    main()
