
import sounddevice as sd
import struct
import math
import time


def capture_audio(label, duration=3):
    audio_data = bytearray()
    callback_errors = []

    def audio_callback(indata, frames, time_info, status):
        audio_data.extend(indata)

        if status:
            callback_errors.append(str(status))

    print(f"\n{label}")
    print(f"Recording for {duration} seconds...")

    try:
        with sd.RawInputStream(
            samplerate=int(sd.query_devices(kind="input")["default_samplerate"]),
            channels=1,
            dtype="int16",
            callback=audio_callback
        ):
            time.sleep(duration)

    except Exception as error:
        print("Microphone error:", error)
        return None

    if len(audio_data) < 2:
        print("No audio data received.")
        return None

    sample_count = len(audio_data) // 2

    samples = struct.unpack(
        "<" + str(sample_count) + "h",
        audio_data[:sample_count * 2]
    )

    rms = math.sqrt(sum(x * x for x in samples) / len(samples))
    peak = max(abs(x) for x in samples)

    result = {
        "rms": round(rms, 2),
        "peak": peak,
        "samples": len(samples),
        "audio_bytes": len(audio_data),
        "errors": callback_errors
    }

    print("RMS:", result["rms"])
    print("Peak:", result["peak"])
    print("Samples:", result["samples"])
    print("Audio bytes:", result["audio_bytes"])

    if callback_errors:
        print("Stream warnings:", callback_errors)

    return result


def validate_microphone():
    print("=" * 45)
    print("INTELLIOS MICROPHONE SIGNAL VALIDATION")
    print("=" * 45)

    try:
        device = sd.query_devices(kind="input")
        print("Input device:", device["name"])
        print("Sample rate:", device["default_samplerate"])

        input("\nPress Enter, then remain SILENT for 3 seconds...")
        silence = capture_audio("SILENCE TEST")

        input("\nPress Enter, then SPEAK normally for 3 seconds...")
        voice = capture_audio("VOICE TEST")

        if silence is None or voice is None:
            print("\nValidation incomplete.")
            return

        print("\n" + "=" * 45)
        print("COMPARISON")
        print("=" * 45)

        print("Silence RMS:", silence["rms"])
        print("Voice RMS:", voice["rms"])

        if silence["rms"] > 0:
            ratio = voice["rms"] / silence["rms"]
            print("Voice/Silence ratio:", round(ratio, 2))
        else:
            ratio = None
            print("Voice/Silence ratio: Not available")

        if ratio is not None and ratio >= 2:
            print("\nRESULT: Voice signal is noticeably stronger.")
        else:
            print("\nRESULT: Voice signal needs further inspection.")

        print("Note: This tests microphone signal, not speech recognition.")

    except Exception as error:
        print("Validation failed:", error)


if __name__ == "__main__":
    validate_microphone()
