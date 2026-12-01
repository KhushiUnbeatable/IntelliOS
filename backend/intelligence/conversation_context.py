
"""
IntelliOS - Conversation Context Manager

Maintains temporary conversation context in memory.
No conversation data is written to disk.
"""

from datetime import datetime, timezone
from copy import deepcopy


class ConversationContext:

    def __init__(self):

        self.clear_context()

    def update_context(
        self,
        user_input,
        intent,
        execution_result=None,
        response=None
    ):
        """
        Store the latest command and its execution details.
        """

        self.context = {
            "last_user_input": user_input,
            "last_intent": intent,
            "last_execution_result": deepcopy(execution_result),
            "last_response": response,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }

        return self.get_context()

    def get_context(self):
        """
        Return a safe copy of the current context.
        """

        return deepcopy(self.context)

    def get_last_intent(self):
        return self.context.get("last_intent")

    def get_last_execution_result(self):
        return deepcopy(
            self.context.get("last_execution_result")
        )

    def get_last_response(self):
        return self.context.get("last_response")

    def has_context(self):

        return self.context.get("last_intent") is not None

    def clear_context(self):
        """
        Clear temporary conversation memory.
        """

        self.context = {
            "last_user_input": None,
            "last_intent": None,
            "last_execution_result": None,
            "last_response": None,
            "updated_at": None
        }

        return True


# Shared context instance for IntelliOS.
conversation_context = ConversationContext()


def main():

    print("=" * 50)
    print("INTELLIOS CONVERSATION CONTEXT TEST")
    print("=" * 50)

    # Test 1: Empty context
    print("\nTest 1: Initial Context")

    print(conversation_context.get_context())
    print("Has context:", conversation_context.has_context())

    # Test 2: Store a sample command
    print("\nTest 2: Store Conversation Context")

    conversation_context.update_context(
        user_input="Show my CPU usage",
        intent="cpu_monitor",
        execution_result={
            "success": True,
            "results": [
                {
                    "success": True,
                    "intent": "cpu_monitor",
                    "data": {
                        "overall_usage_percent": 75.0
                    }
                }
            ]
        },
        response="Your current CPU usage is 75 percent."
    )

    print(conversation_context.get_context())

    # Test 3: Retrieve context
    print("\nTest 3: Retrieve Last Intent")

    print("Last intent:", conversation_context.get_last_intent())

    print(
        "Last response:",
        conversation_context.get_last_response()
    )

    # Test 4: Clear context
    print("\nTest 4: Clear Context")

    conversation_context.clear_context()

    print("Has context:", conversation_context.has_context())

    print("\nContext manager test completed.")


if __name__ == "__main__":
    main()
