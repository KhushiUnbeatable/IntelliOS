import re
import sys
from typing import Optional

from backend.intelligence.voice_stt_test import record_audio
from backend.intelligence.tts_engine import speak_text
from backend.intelligence.unified_voice_pipeline import (
    pipeline,
    OrbState
)


EXIT_COMMANDS = {
    "exit",
    "quit",
    "stop listening",
    "goodbye intellios",
    "exit intellios",
    "bye"
}


def normalize_command(text: str) -> str:
    """Normalize recognized speech for exit detection."""
    return re.sub(
        r"[^\w\s]",
        "",
        text.strip().lower()
    ).strip()


def display_dynamic_panel(panel: Optional[dict]):
    """Render dynamic UI panel in the console."""
    if not panel:
        return

    title = panel.get("title", "SYSTEM PANEL")
    status = panel.get("status", "ACTIVE")
    data = panel.get("data", {})

    print("\n" + "┌" + "─" * 58 + "┐")
    print(f"│  DYNAMIC PANEL: {title.upper():<39} [{status}] │")
    print("├" + "─" * 58 + "┤")

    panel_type = panel.get("type")
    if panel_type == "cpu_panel":
        usage = data.get("overall_usage_percent", 0.0)
        phys = data.get("physical_cores", 0)
        logi = data.get("logical_cores", 0)
        freq = data.get("current_frequency_mhz", "N/A")
        recommendation = data.get("recommendation", "")

        # Visual progress bar
        bar_len = 28
        filled = int((usage / 100.0) * bar_len)
        bar = "█" * filled + "░" * (bar_len - filled)

        print(f"│  CPU Load: [{bar}] {usage:>5.1f}% │")
        print(f"│  Cores: {phys} Physical / {logi} Logical                              │")
        if freq != "N/A":
            print(f"│  Clock Frequency: {freq} MHz                                │")
        if recommendation:
            print(f"│  Insight: {recommendation:<46} │")

    elif panel_type == "memory_panel":
        usage = data.get("usage_percent", 0.0)
        total = data.get("total_gb", 0.0)
        used = data.get("used_gb", 0.0)
        avail = data.get("available_gb", 0.0)

        bar_len = 28
        filled = int((usage / 100.0) * bar_len)
        bar = "█" * filled + "░" * (bar_len - filled)

        print(f"│  RAM Load: [{bar}] {usage:>5.1f}% │")
        print(f"│  Usage: {used:.2f} GB used of {total:.2f} GB ({avail:.2f} GB free)         │")

    elif panel_type == "process_panel":
        top_cpu = data.get("top_cpu", [])[:3]
        print("│  Top CPU Consumers:                                      │")
        for proc in top_cpu:
            p_name = proc.get("name", "Unknown")[:20]
            p_cpu = proc.get("cpu_percent", 0.0)
            p_pid = proc.get("pid", 0)
            print(f"│    • {p_name:<20} (PID {p_pid:<6}) -> {p_cpu:>5.1f}% CPU   │")

    elif panel_type == "disk_panel":
        drives = data.get("drives", [])
        for d in drives:
            dev = d.get("device", "Disk")
            u = d.get("usage_percent", 0.0)
            tot = d.get("total_gb", 0.0)
            free = d.get("free_gb", 0.0)
            print(f"│  {dev:<6} {u:>5.1f}% used ({free:.1f} GB free of {tot:.1f} GB)             │")

    print("└" + "─" * 58 + "┘")


def render_orb_status(state: str, message: Optional[str] = None):
    """Visual animated orb indicator."""
    indicators = {
        OrbState.READY: "● [ORB: READY] Idle, listening for command...",
        OrbState.LISTENING: "◉ [ORB: LISTENING] Speak now! Recording microphone audio...",
        OrbState.THINKING: "◈ [ORB: THINKING] Processing command & retrieving OS telemetry...",
        OrbState.SPEAKING: "🔊 [ORB: SPEAKING] Speaking response aloud via Windows SAPI TTS..."
    }
    line = indicators.get(state, f"[ORB: {state.upper()}]")
    if message:
        line += f" ({message})"
    print(f"\n>>> {line}")


def run_voice_command():
    print("=" * 60)
    print("             INTELLIOS TWO-WAY VOICE ASSISTANT")
    print("=" * 60)

    # Subscribe console to live animated orb state changes
    pipeline.subscribe_orb_state(render_orb_status)

    print("\nInitializing Whisper STT model...")
    pipeline.get_recognizer()
    print("Sherpa-ONNX Whisper STT loaded.")

    print("\nIntelliOS is ready.")
    print("Speak an OS command (e.g., 'What is my CPU usage?').")
    print("Say 'exit' or 'quit' to stop the session.")

    # Initial voice greeting spoken aloud via Windows SAPI TTS
    greeting = "Hello! IntelliOS is ready. What would you like to know today?"
    pipeline.set_orb_state(OrbState.SPEAKING)
    print(f"\nIntelliOS: {greeting}")
    try:
        speak_text(greeting)
    except Exception as err:
        print(f"(SAPI TTS notification: {err})")
    finally:
        pipeline.set_orb_state(OrbState.READY)

    while True:
        try:
            pipeline.set_orb_state(OrbState.LISTENING)
            waveform, source_rate = record_audio()

            pipeline.set_orb_state(OrbState.THINKING)
            recognized_text = pipeline.transcribe(waveform, source_rate)

            if not recognized_text:
                print("\nNo speech detected. Please speak clearly.")
                pipeline.set_orb_state(OrbState.READY)
                continue

            print(f"\nYou said: \"{recognized_text}\"")

            normalized = normalize_command(recognized_text)
            if normalized in EXIT_COMMANDS:
                farewell = "Goodbye! IntelliOS voice session is ending."
                print(f"\nIntelliOS: {farewell}")
                pipeline.set_orb_state(OrbState.SPEAKING)
                speak_text(farewell)
                pipeline.set_orb_state(OrbState.READY)
                break

            # Process through unified conversation & command pipeline
            result = pipeline.process_command(
                user_input=recognized_text,
                speak_aloud=True,
                source="voice"
            )

            # Display response text
            print(f"\nIntelliOS: {result['response']}")

            # Display dynamic UI panel if available
            if result.get("dynamic_panel"):
                display_dynamic_panel(result["dynamic_panel"])

            print(f"[Latency: {result.get('elapsed_seconds', 0)}s]")

        except KeyboardInterrupt:
            print("\nVoice session interrupted.")
            break
        except Exception as error:
            print(f"\nCommand processing error: {error}")
            pipeline.set_orb_state(OrbState.READY)

    pipeline.unsubscribe_orb_state(render_orb_status)
    print("\nIntelliOS voice session ended.")


if __name__ == "__main__":
    run_voice_command()
