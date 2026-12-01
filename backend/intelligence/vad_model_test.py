
from pathlib import Path
import sherpa_onnx


def load_vad():
    # Locate IntelliOS project root
    project_root = Path(__file__).resolve().parents[2]

    # Silero VAD model path
    model_path = (
        project_root
        / "models"
        / "silero-vad"
        / "silero_vad.onnx"
    )

    # Verify model file
    if not model_path.is_file():
        raise FileNotFoundError(
            f"Silero VAD model not found: {model_path}"
        )

    # Create VAD configuration
    config = sherpa_onnx.VadModelConfig()

    config.silero_vad.model = str(model_path)
    config.silero_vad.threshold = 0.5
    config.silero_vad.min_silence_duration = 0.5
    config.silero_vad.min_speech_duration = 0.25
    config.silero_vad.max_speech_duration = 20.0
    config.silero_vad.window_size = 512

    config.sample_rate = 16000
    config.num_threads = 1
    config.provider = "cpu"
    config.debug = False

    # Initialize VAD detector
    vad = sherpa_onnx.VoiceActivityDetector(
        config,
        buffer_size_in_seconds=30
    )

    return vad, model_path


def main():
    print("=" * 50)
    print("INTELLIOS VAD MODEL LOADING TEST")
    print("=" * 50)

    print("\nLoading Silero VAD model...")

    vad, model_path = load_vad()

    print("\nModel loaded successfully!")

    print("Model path:", model_path)

    print(
        "Model size:",
        round(model_path.stat().st_size / 1024, 2),
        "KB"
    )

    print("\nDetector API checks:")

    print("Empty:", vad.empty())

    print(
        "Speech detected initially:",
        vad.is_speech_detected()
    )

    vad.reset()

    print("Reset operation: SUCCESS")

    print("\nSample rate: 16000 Hz")
    print("Window size: 512 samples")
    print("Execution provider: CPU")

    print("\nVAD MODEL LOADING TEST PASSED")


if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        print("\nVAD MODEL TEST FAILED")
        print("Error:", error)
        raise
