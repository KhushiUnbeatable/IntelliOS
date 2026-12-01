
"""
IntelliOS - Follow-up Question Interpreter

Understands follow-up questions using the previous
conversation context. This module only interprets;
it does not execute OS operations.
"""

import re


FOLLOWUP_PATTERNS = {
    "evaluate_metric": [
        "is that high",
        "is it high",
        "is this high",
        "is that normal",
        "is it normal",
        "how much is that",
        "what does that mean"
    ],
    "explain_process": [
        "why is it using so much",
        "why is it consuming so much",
        "why is this process using so much",
        "why is this process consuming so much",
        "why is this app using so much",
        "why is this application using so much",
        "why does it use so much cpu",
        "why does it use so much memory",
        "why is it taking so much memory",
        "why is it taking so much cpu",
        "what is this process doing",
        "what is this app doing"
    ],

    "resource_consumers": [
        "what is consuming my cpu",
        "what is using my cpu",
        "which process is using cpu",
        "what is consuming my memory",
        "what is using my ram",
        "which process is using memory"
    ],

    "optimization_tips": [
        "how can i reduce it",
        "how to reduce it",
        "how can i improve it",
        "how do i fix it",
        "how can i optimize it",
        "how to improve performance"
    ],

    "explain_metric": [
        "why is it high",
        "why is that high",
        "why is it happening",
        "explain that",
        "tell me more",
        "why",
        "is that drive almost full",
        "is storage usage high",
        "what should i review",
        "show that again"
    ],

    "locator_path": [
        "what is the path",
        "show me the path",
        "where is the first result",
        "where is it located",
        "what is its location"
    ],

    "locator_more_results": [
        "show more results",
        "show me more results",
        "show more matches",
        "show me more matches"
    ],

    "locator_continue": [
        "continue search",
        "continue the search",
        "keep searching",
        "continue searching"
    ]
}


def normalize_text(text):
    """Normalize user input for phrase matching."""
    return re.sub(
        r"[^\w\s]",
        "",
        text.strip().lower()
    ).strip()


def interpret_followup(user_input, context=None):
    """
    Identify whether the input is a follow-up question.

    Returns an interpretation dictionary.
    """

    normalized_input = normalize_text(user_input)

    if not normalized_input:
        return {
            "success": False,
            "is_followup": False,
            "message": "Empty input."
        }

    last_intent = None

    if isinstance(context, dict):
        last_intent = context.get("last_intent")

    for action, phrases in FOLLOWUP_PATTERNS.items():

        for phrase in phrases:

            if normalized_input == phrase or normalized_input.startswith(
                phrase + " "
            ):
                if last_intent is None:
                    return {
                        "success": True,
                        "is_followup": False,
                        "action": None,
                        "intent": None,
                        "message": (
                            "Follow-up detected, but no previous "
                            "conversation context is available."
                        )
                    }

                return {
                    "success": True,
                    "is_followup": True,
                    "action": action,
                    "intent": last_intent,
                    "user_input": user_input,
                    "message": "Follow-up question understood."
                }

    return {
        "success": True,
        "is_followup": False,
        "action": None,
        "intent": None,
        "user_input": user_input,
        "message": "This does not match a known follow-up pattern."
    }


def main():

    print("=" * 55)
    print("INTELLIOS FOLLOW-UP INTERPRETER TEST")
    print("=" * 55)

    # Test context: previous command was CPU monitoring.
    test_context = {
        "last_intent": "cpu_monitor"
    }

    test_questions = [
        "Is that high?",
        "What is consuming my CPU?",
        "How can I reduce it?",
        "Why is it high?",
        "Open Notepad",
        "Why is it using so much?",
    ]

    for question in test_questions:

        result = interpret_followup(
            question,
            test_context
        )

        print("\nUser:", question)
        print("Interpreter:", result)

    print("\nTest without previous context:")

    result = interpret_followup(
        "Is that high?",
        {"last_intent": None}
    )

    print(result)

    print("\nFollow-up interpreter test completed.")


if __name__ == "__main__":
    main()
