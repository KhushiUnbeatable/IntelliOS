
import inspect
import sherpa_onnx


def print_signature(name, obj):
    try:
        print(f"{name}{inspect.signature(obj)}")
    except (TypeError, ValueError):
        print(f"{name}: signature not exposed by Python")


def main():
    print("=" * 50)
    print("INTELLIOS VAD API COMPATIBILITY TEST")
    print("=" * 50)

    print("\nSherpa-ONNX version:")
    print(getattr(sherpa_onnx, "__version__", "Not exposed"))

    print("\nChecking required VAD classes...")

    required_classes = [
        "VadModelConfig",
        "VoiceActivityDetector"
    ]

    for class_name in required_classes:
        available = hasattr(sherpa_onnx, class_name)
        print(f"{class_name}: {'AVAILABLE' if available else 'MISSING'}")

    if not all(
        hasattr(sherpa_onnx, name)
        for name in required_classes
    ):
        print("\nVAD API compatibility: FAILED")
        return

    print("\nChecking VAD configuration...")

    config = sherpa_onnx.VadModelConfig()

    print("Default sample rate:", config.sample_rate)

    silero = config.silero_vad

    print("Silero VAD configuration attributes:")

    for attribute in [
        "model",
        "threshold",
        "min_silence_duration",
        "min_speech_duration",
        "max_speech_duration",
        "window_size"
    ]:
        try:
            print(f"{attribute}: {getattr(silero, attribute)}")
        except Exception as error:
            print(f"{attribute}: UNAVAILABLE ({error})")

    print("\nChecking VAD detector API...")

    detector_class = sherpa_onnx.VoiceActivityDetector

    print_signature(
        "VoiceActivityDetector",
        detector_class
    )

    print("\nAvailable detector methods:")

    for method in [
        "accept_waveform",
        "empty",
        "front",
        "pop",
        "clear",
        "reset",
        "is_speech_detected"
    ]:
        print(
            f"{method}: "
            f"{'AVAILABLE' if hasattr(detector_class, method) else 'NOT EXPOSED'}"
        )

    print("\nVAD API compatibility check completed.")
    print("No model was loaded and no audio was recorded.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nVAD API TEST FAILED")
        print("Error:", error)
        raise
