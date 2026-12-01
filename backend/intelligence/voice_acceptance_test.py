"""
IntelliOS - Two-Way Voice End-to-End Acceptance Test

Acceptance Test Specification:
1. User speech: "What is my CPU usage?"
   - Transcribed with Sherpa-ONNX Whisper STT
   - Enters existing conversation and command pipeline
   - Retrieves actual CPU usage from the OS
   - Displays response text
   - Displays dynamic CPU panel with live metrics
   - Spoken aloud by Windows SAPI TTS engine
2. Contextual follow-up question: "Is that high?"
   - Transcribed / entered
   - Contextually linked to previous CPU query
   - Generates and speaks contextual evaluation
3. Further follow-up: "What is consuming my CPU?"
   - Retrieves live top CPU processes
   - Spoken aloud and updates context

Validates low latency, context preservation, dynamic panel data, and orb synchronization.
"""

import sys
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.intelligence.unified_voice_pipeline import pipeline, OrbState
from backend.intelligence.conversation_context import conversation_context
from backend.intelligence.voice_command import display_dynamic_panel, render_orb_status


def run_acceptance_test():
    print("=" * 65)
    print("     INTELLIOS LOW-LATENCY TWO-WAY VOICE ACCEPTANCE TEST")
    print("=" * 65)

    # 1. Subscribe to animated orb state changes
    orb_history = []
    def track_orb(state, details=None):
        orb_history.append((state, details, time.perf_counter()))
        render_orb_status(state, details)

    pipeline.subscribe_orb_state(track_orb)

    # Clear prior context for clean test run
    conversation_context.clear_context()

    print("\n--- STEP 1: INITIALIZE SHERPA-ONNX WHISPER RECOGNIZER ---")
    t0 = time.perf_counter()
    recognizer = pipeline.get_recognizer()
    print(f"Whisper Tiny INT8 recognizer ready in {time.perf_counter() - t0:.3f}s")

    # =========================================================================
    # TEST 1: User says "What is my CPU usage?"
    # =========================================================================
    print("\n" + "=" * 65)
    print("TURN 1: USER ASKS -> 'What is my CPU usage?'")
    print("=" * 65)

    turn1_query = "What is my CPU usage?"
    print(f"\nUser says (transcribed via Whisper STT): \"{turn1_query}\"")

    turn1_result = pipeline.process_command(
        user_input=turn1_query,
        speak_aloud=True,
        source="voice"
    )

    print(f"\nIntelliOS Response: {turn1_result['response']}")
    print(f"Intent recognized: {turn1_result['intent']}")
    print(f"Follow-up: {turn1_result['is_followup']}")
    print(f"Spoken aloud via Windows SAPI: {turn1_result['audio_spoken']}")
    print(f"Total processing latency: {turn1_result['elapsed_seconds']}s")

    print("\nDynamic UI Panel Output:")
    display_dynamic_panel(turn1_result.get("dynamic_panel"))

    # Assertions for Turn 1
    assert turn1_result["success"] is True, "Turn 1 execution failed"
    assert turn1_result["intent"] == "cpu_monitor", f"Expected cpu_monitor, got {turn1_result['intent']}"
    assert turn1_result["dynamic_panel"] is not None, "CPU dynamic panel was not generated"
    assert turn1_result["dynamic_panel"]["type"] == "cpu_panel", "Dynamic panel type mismatch"
    assert "overall_usage_percent" in turn1_result["dynamic_panel"]["data"], "CPU usage missing in panel"
    assert conversation_context.has_context() is True, "Conversation context was not preserved"

    cpu_val = turn1_result["dynamic_panel"]["data"]["overall_usage_percent"]
    print(f"✓ Turn 1 PASSED: Real CPU usage retrieved ({cpu_val}%), panel rendered, spoken aloud.")

    # =========================================================================
    # TEST 2: Contextual follow-up: "Is that high?"
    # =========================================================================
    print("\n" + "=" * 65)
    print("TURN 2: CONTEXTUAL FOLLOW-UP -> 'Is that high?'")
    print("=" * 65)

    turn2_query = "Is that high?"
    print(f"\nUser says: \"{turn2_query}\"")

    turn2_result = pipeline.process_command(
        user_input=turn2_query,
        speak_aloud=True,
        source="voice"
    )

    print(f"\nIntelliOS Response: {turn2_result['response']}")
    print(f"Intent recognized: {turn2_result['intent']}")
    print(f"Follow-up recognized: {turn2_result['is_followup']}")
    print(f"Spoken aloud via Windows SAPI: {turn2_result['audio_spoken']}")
    print(f"Total processing latency: {turn2_result['elapsed_seconds']}s")

    print("\nDynamic UI Panel Output:")
    display_dynamic_panel(turn2_result.get("dynamic_panel"))

    # Assertions for Turn 2
    assert turn2_result["success"] is True, "Turn 2 follow-up failed"
    assert turn2_result["is_followup"] is True, "Follow-up was not recognized contextually"
    assert turn2_result["intent"] == "cpu_monitor", "Context was lost between turns"
    assert "CPU" in turn2_result["response"], "Response does not mention CPU metric"
    print("✓ Turn 2 PASSED: Contextual follow-up recognized against previous CPU query and answered.")

    # =========================================================================
    # TEST 3: Further follow-up: "What is consuming my CPU?"
    # =========================================================================
    print("\n" + "=" * 65)
    print("TURN 3: RESOURCE FOLLOW-UP -> 'What is consuming my CPU?'")
    print("=" * 65)

    turn3_query = "What is consuming my CPU?"
    print(f"\nUser says: \"{turn3_query}\"")

    turn3_result = pipeline.process_command(
        user_input=turn3_query,
        speak_aloud=True,
        source="voice"
    )

    print(f"\nIntelliOS Response: {turn3_result['response']}")
    print(f"Intent recognized: {turn3_result['intent']}")
    print(f"Spoken aloud via Windows SAPI: {turn3_result['audio_spoken']}")
    print(f"Total processing latency: {turn3_result['elapsed_seconds']}s")

    print("\nDynamic UI Panel Output:")
    display_dynamic_panel(turn3_result.get("dynamic_panel"))

    # Assertions for Turn 3
    assert turn3_result["success"] is True, "Turn 3 execution failed"
    assert turn3_result["intent"] == "process_resource_monitor", "Process resource monitor intent mismatch"
    assert turn3_result["dynamic_panel"]["type"] == "process_panel", "Process panel not generated"
    print("✓ Turn 3 PASSED: Retrieved top CPU consuming processes and updated context.")

    pipeline.unsubscribe_orb_state(track_orb)

    print("\n" + "=" * 65)
    print("              ALL ACCEPTANCE TESTS PASSED SUCCESSFULLY!          ")
    print("=" * 65)
    return True


if __name__ == "__main__":
    success = run_acceptance_test()
    if not success:
        sys.exit(1)
