
"""
IntelliOS - Context-aware Conversation Manager

Connects conversation context and follow-up interpreter.
This module does not execute OS operations.
"""

from backend.intelligence.conversation_context import (
    conversation_context
)

from backend.intelligence.followup_interpreter import (
    interpret_followup
)


def understand_user_input(user_input):

    if not isinstance(user_input, str) or not user_input.strip():
        return {
            "success": False,
            "input_type": "invalid",
            "message": "Please provide a valid command."
        }

    context = conversation_context.get_context()

    interpretation = interpret_followup(
        user_input,
        context
    )

    if interpretation.get("is_followup"):

        return {
            "success": True,
            "input_type": "followup",
            "action": interpretation.get("action"),
            "previous_intent": interpretation.get("intent"),
            "user_input": user_input,
            "message": "Follow-up connected to previous conversation."
        }

    return {
        "success": True,
        "input_type": "new_command",
        "action": None,
        "previous_intent": None,
        "user_input": user_input,
        "message": "Treating input as a new command."
    }


def main():

    print("=" * 55)
    print("INTELLIOS CONVERSATION MANAGER TEST")
    print("=" * 55)

    # Store a previous CPU command.
    conversation_context.update_context(
        user_input="Show my CPU usage",
        intent="cpu_monitor",
        execution_result=None,
        response="Your CPU usage is 75 percent."
    )

    test_questions = [
        "Is that high?",
        "What is consuming my CPU?",
        "How can I reduce it?",
        "Open Notepad"
    ]

    for question in test_questions:

        result = understand_user_input(question)

        print("\nUser:", question)
        print("Understanding:", result)

    print("\nClearing conversation context...")

    conversation_context.clear_context()

    result = understand_user_input("Is that high?")

    print("\nWithout previous context:")
    print(result)

    print("\nConversation manager test completed.")


if __name__ == "__main__":
    main()
