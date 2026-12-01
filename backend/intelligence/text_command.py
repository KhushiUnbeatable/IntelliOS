
from backend.intelligence.command_router import (
    route_command,
    get_available_commands
)

from backend.intelligence.command_executor import (
    execute_command,
    execute_single_intent
)

from backend.intelligence.os_module_mapper import map_single_intent

from backend.intelligence.response_generator import generate_response

from backend.intelligence.conversation_context import conversation_context
from backend.intelligence.conversation_manager import understand_user_input

from backend.intelligence.followup_response_generator import (
    generate_followup_response,
    generate_resource_consumer_response,
    generate_process_explanation_response
)


EXIT_COMMANDS = {
    "exit",
    "quit",
    "close",
    "stop",
    "bye"
}


# Maps an intent to a fresh OS command.
FRESH_COMMANDS = {
    "cpu_monitor": "Show my CPU usage",
    "memory_monitor": "Show my memory usage",
    "disk_monitor": "Show my disk usage",
    "network_monitor": "Show my network status",
    "system_info": "Show my system information",
    "storage_overview": "Show my storage usage",
    "storage_applications": "Show my installed applications",
    "storage_games": "Show my installed games",
    "largest_files": "Show my largest files",
    "largest_folders": "Show my largest folders",
    "duplicate_files": "Find duplicate files",
    "storage_recommendations": "Give me a storage report"
}


def show_help():
    """Display supported IntelliOS commands."""

    commands = get_available_commands()

    print("\nIntelliOS can help you with:\n")

    for intent, keywords in commands["intents"].items():

        if intent == "help":
            continue

        print(f"- {intent.replace('_', ' ').title()}")

    print("\nExample commands:")
    print("- Show my CPU usage")
    print("- Show my memory usage")
    print("- Show my disk usage")
    print("- Show my network status")
    print("- Show my system information")


def is_ambiguous_followup(user_input):
    """Detect follow-up questions that need previous context."""

    normalized = user_input.lower().strip()

    import re
    normalized = re.sub(r"[^\w\s]", "", normalized)
    normalized = " ".join(normalized.split())

    ambiguous_phrases = {
        "is that high",
        "is it high",
        "is this high",
        "is that normal",
        "is it normal",
        "how much is that",
        "what does that mean",
        "why is that high",
        "why is it high",
        "why is it happening",
        "explain that",
        "tell me more",
        "what is consuming it",
        "what is using it",
        "how can i reduce it",
        "how to reduce it",
        "how can i improve it",
        "how do i fix it",
        "how can i optimize it",
        "how to improve performance"
    }

    return normalized in ambiguous_phrases


def determine_resource_type(previous_input):
    """
    Determine whether the previous process query was about
    CPU or memory.
    """

    normalized = (previous_input or "").lower()

    if "memory" in normalized or "ram" in normalized:
        return "memory"

    return "cpu"


def get_top_process_pid(execution_result, resource_type="cpu"):
    """
    Extract the PID of the top CPU or memory-consuming process.
    """

    if not isinstance(execution_result, dict):
        return None

    if not execution_result.get("success"):
        return None

    results = execution_result.get("results", [])

    if not isinstance(results, list):
        return None

    process_data = None

    for item in results:

        if not isinstance(item, dict):
            continue

        if (
            item.get("success")
            and item.get("intent") == "process_resource_monitor"
        ):
            process_data = item.get("data")
            break

    if not isinstance(process_data, dict):
        return None

    if resource_type == "memory":
        resource_data = process_data.get(
            "top_memory_processes",
            {}
        )
    else:
        resource_data = process_data.get(
            "top_cpu_processes",
            {}
        )

    if not isinstance(resource_data, dict):
        return None

    processes = resource_data.get("top_processes", [])

    if not isinstance(processes, list) or not processes:
        return None

    top_process = processes[0]

    if not isinstance(top_process, dict):
        return None

    pid = top_process.get("pid")

    if isinstance(pid, bool):
        return None

    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None

    if pid <= 0:
        return None

    return pid


def execute_deep_process_inspection(pid, user_input):
    """
    Execute read-only process inspection through:
    OS Module Mapper -> Safety Manager -> Command Executor.

    Only the dedicated process_inspection intent is used.
    """

    if isinstance(pid, bool):
        return {
            "success": False,
            "message": "Invalid process PID."
        }

    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return {
            "success": False,
            "message": "Invalid process PID."
        }

    if pid <= 0:
        return {
            "success": False,
            "message": "Process PID must be positive."
        }

    # Step 1: Map the dedicated inspection intent.
    mapped_item = map_single_intent("process_inspection")

    if not isinstance(mapped_item, dict):
        return {
            "success": False,
            "message": "Process inspection intent mapping failed."
        }

    if not mapped_item.get("success"):
        return {
            "success": False,
            "message": mapped_item.get(
                "message",
                "Process inspection mapping failed."
            )
        }

    # Step 2: Execute through the safety-controlled executor.
    # Only the PID argument is permitted by command_executor.
    inspection_result = execute_single_intent(
        mapped_item=mapped_item,
        command=user_input,
        function_args={
            "pid": pid
        }
    )

    return inspection_result


def process_followup(user_input, conversation_result):
    """Process context-aware follow-up questions."""

    action = conversation_result.get("action")
    previous_intent = conversation_result.get("previous_intent")

    previous_context = conversation_context.get_context()

    previous_input = (
        previous_context.get("last_user_input") or ""
    )

    resource_type = determine_resource_type(previous_input)

    # ----------------------------------------------
    # RESOURCE CONSUMER QUESTIONS
    # ----------------------------------------------

    if action == "resource_consumers":

        if resource_type == "memory":
            command = "Which apps are using the most memory?"
        else:
            command = "What is consuming my CPU?"

        execution_result = execute_command(command)

        if not execution_result.get("success"):
            return generate_response(execution_result)

        response = generate_resource_consumer_response(
            execution_result
        )

        conversation_context.update_context(
            user_input=user_input,
            intent="process_resource_monitor",
            execution_result=execution_result,
            response=response
        )

        return response

    # ----------------------------------------------
    # DEEP PROCESS EXPLANATION
    # ----------------------------------------------

    if action == "explain_process":

        if previous_intent != "process_resource_monitor":
            return (
                "I could not identify the process you are referring to. "
                "First ask me which processes are consuming your CPU "
                "or memory."
            )

        # Step 1: Fetch fresh resource information.
        if resource_type == "memory":
            command = "Which apps are using the most memory?"
        else:
            command = "What is consuming my CPU?"

        execution_result = execute_command(command)

        if not execution_result.get("success"):
            return generate_response(execution_result)

        # Step 2: Identify the top process PID.
        pid = get_top_process_pid(
            execution_result,
            resource_type=resource_type
        )

        inspection_result = None

        # Step 3: Perform deep inspection through safety manager.
        if pid is not None:

            inspection_result = execute_deep_process_inspection(
                pid=pid,
                user_input=user_input
            )

        # Step 4: Generate explanation using both results.
        response = generate_process_explanation_response(
            execution_result=execution_result,
            resource_type=resource_type,
            inspection_result=inspection_result
        )

        # Preserve the original resource query in context.
        # This prevents a memory follow-up from becoming CPU context.
        conversation_context.update_context(
            user_input=previous_input or user_input,
            intent="process_resource_monitor",
            execution_result=execution_result,
            response=response
        )

        return response

    # ----------------------------------------------
    # ORDINARY METRIC FOLLOW-UPS
    # ----------------------------------------------

    if previous_intent not in FRESH_COMMANDS:
        return (
            "I could not identify which system metric you are "
            "referring to. Please specify CPU, memory, disk, "
            "or network."
        )

    fresh_command = FRESH_COMMANDS[previous_intent]

    execution_result = execute_command(fresh_command)

    if not execution_result.get("success"):
        return generate_response(execution_result)

    response = generate_followup_response(
        action=action,
        intent=previous_intent,
        execution_result=execution_result
    )

    conversation_context.update_context(
        user_input=user_input,
        intent=previous_intent,
        execution_result=execution_result,
        response=response
    )

    return response


def process_text_command(user_input):
    """Process typed commands and context-aware follow-ups."""

    if not isinstance(user_input, str) or not user_input.strip():
        return "Please enter a valid command."

    user_input = user_input.strip()

    # Step 1: Understand whether this is a new command or follow-up.
    conversation_result = understand_user_input(user_input)

    # Step 2: Handle context-aware follow-ups.
    if conversation_result.get("input_type") == "followup":
        return process_followup(
            user_input,
            conversation_result
        )

    # Step 3: Do not guess the metric when context is missing.
    if (
        not conversation_context.has_context()
        and is_ambiguous_followup(user_input)
    ):
        return (
            "Which metric are you referring to: CPU, memory, or disk? "
            "Please specify so I can check it."
        )

    # Step 4: Route a new command.
    routing_result = route_command(user_input)
    intent = routing_result.get("intent")

    # Step 5: Handle greetings.
    if intent == "greeting":
        return "Hello! I am IntelliOS. How can I help you?"

    # Step 6: Handle help.
    if intent == "help":
        show_help()
        return None

    # Step 7: Handle unrecognized commands.
    if not routing_result.get("success"):
        return (
            "Sorry, I could not understand that command. "
            "Type 'help' to see available commands."
        )

    # Step 8: Execute through the existing safety-controlled executor.
    execution_result = execute_command(user_input)

    # Step 9: Generate the appropriate response.
    if intent == "process_resource_monitor":

        response = generate_resource_consumer_response(
            execution_result
        )

    else:

        response = generate_response(execution_result)

    # Step 10: Save successful command context in RAM.
    if execution_result.get("success"):

        conversation_context.update_context(
            user_input=user_input,
            intent=intent,
            execution_result=execution_result,
            response=response
        )

    return response


def run_text_command(speak_aloud=True):
    """Start the IntelliOS typed command interface."""
    from backend.intelligence.unified_voice_pipeline import pipeline
    from backend.intelligence.voice_command import display_dynamic_panel

    print("\n" + "=" * 50)
    print("          INTELLIOS TEXT ASSISTANT")
    print("=" * 50)

    print("\nIntelliOS is ready.")
    print("Type 'help' to see available commands.")
    print("Type 'exit' to close the assistant.")

    while True:

        try:
            user_input = input("\nYou: ").strip()

            if user_input.lower() in EXIT_COMMANDS:
                print("\nIntelliOS: Goodbye! Have a great day.")
                break

            result = pipeline.process_command(
                user_input=user_input,
                speak_aloud=speak_aloud,
                source="text"
            )

            if result.get("response"):
                print(f"\nIntelliOS: {result['response']}")

            if result.get("dynamic_panel"):
                display_dynamic_panel(result["dynamic_panel"])

        except KeyboardInterrupt:
            print("\n\nIntelliOS: Session interrupted. Goodbye!")
            break

        except Exception as error:
            print(f"\nIntelliOS: An error occurred: {error}")


if __name__ == "__main__":
    run_text_command()
