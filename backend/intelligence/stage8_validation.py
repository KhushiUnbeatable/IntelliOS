"""
Targeted validation for Stage 8 conversational storage routing.
"""

from backend.intelligence.command_router import detect_intent, route_command
from backend.intelligence.command_executor import execute_command
from backend.intelligence.conversation_context import conversation_context
from backend.intelligence.conversation_manager import understand_user_input
from backend.intelligence.safety_manager import check_permission
from backend.intelligence.unified_voice_pipeline import pipeline


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_stage8():
    tests = []
    examples = {
        "Show my storage usage": "storage_overview",
        "Which drive has the most free space": "storage_overview",
        "Show my largest files": "largest_files",
        "Show my largest folders": "largest_folders",
        "Show my installed applications": "storage_applications",
        "Show my installed games": "storage_games",
        "Find duplicate files": "duplicate_files",
        "Give me a storage report": "storage_recommendations",
    }

    for command, expected in examples.items():
        routing = route_command(command)
        tests.append(run_test(
            f"Routes: {command}",
            routing.get("success") is True
            and routing.get("intent") == expected,
            f"Expected {expected}, received {routing.get('intent')}.",
        ))

    find_files = route_command("Find files in my documents")
    tests.append(run_test(
        "Find Files routing remains blocked",
        find_files.get("intent") in ("file_system", "unknown"),
        "Find Files must not become an approved storage intent.",
    ))
    if find_files.get("success"):
        blocked = execute_command("Find files in my documents")
        tests.append(run_test(
            "Find Files execution remains blocked",
            blocked.get("success") is False,
            blocked.get("error", ""),
        ))
    else:
        tests.append(run_test(
            "Find Files execution remains blocked",
            True,
            "The command was not understood and therefore was not executable.",
        ))

    blocked_duplicate = check_permission(
        intent="file_system",
        confirmation=None,
        command="Find files",
    )
    tests.append(run_test(
        "Universal file-system intent remains blocked",
        blocked_duplicate.get("allowed") is False,
    ))

    conversation_context.clear_context()
    text_result = pipeline.process_command(
        "Show my storage usage",
        speak_aloud=False,
        source="typed",
    )
    tests.append(run_test(
        "Typed storage command works",
        text_result.get("success") is True
        and text_result.get("intent") == "storage_overview"
        and text_result.get("dynamic_panel", {}).get("type") == "storage_overview_panel",
    ))

    followup = understand_user_input("Why is that high?")
    tests.append(run_test(
        "Storage follow-up uses existing context",
        followup.get("input_type") == "followup"
        and followup.get("previous_intent") == "storage_overview",
    ))

    voice_result = pipeline.process_command(
        "Show my installed applications",
        speak_aloud=False,
        source="voice",
    )
    tests.append(run_test(
        "Voice/text-compatible application command works",
        voice_result.get("success") is True
        and voice_result.get("intent") == "storage_applications"
        and voice_result.get("dynamic_panel", {}).get("type") == "applications_panel",
    ))

    context_switches = {
        "Show my largest files": "largest_files",
        "Show my largest folders": "largest_folders",
        "Find duplicate files": "duplicate_files",
        "Give me a storage report": "storage_recommendations",
        "Show my installed games": "storage_games",
    }
    for command, expected_intent in context_switches.items():
        result = pipeline.process_command(
            command,
            speak_aloud=False,
            source="typed",
        )
        tests.append(run_test(
            f"Context switch works: {command}",
            result.get("success") is True
            and result.get("intent") == expected_intent
            and result.get("dynamic_panel") is not None,
            f"Expected intent {expected_intent}.",
        ))

    conversation_context.clear_context()
    unknown_followup = understand_user_input("Is that high?")
    tests.append(run_test(
        "Follow-up without context is not falsely connected",
        unknown_followup.get("input_type") == "new_command",
    ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nStage 8 conversational validation:")
    print(f"  Total: {len(tests)}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")

    return {
        "success": failed == 0,
        "total_tests": len(tests),
        "passed": passed,
        "failed": failed,
    }


if __name__ == "__main__":
    validate_stage8()
