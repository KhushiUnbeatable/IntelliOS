
from pathlib import Path
import sherpa_onnx


def test_whisper_model():
    # Resolve project root dynamically
    project_root = Path(__file__).resolve().parents[2]

    model_dir = project_root / "models" / "sherpa-onnx-whisper-tiny"

    encoder = model_dir / "tiny-encoder.int8.onnx"
    decoder = model_dir / "tiny-decoder.int8.onnx"
    tokens = model_dir / "tiny-tokens.txt"

    print("=" * 45)
    print("INTELLIOS WHISPER MODEL LOADING TEST")
    print("=" * 45)

    # Verify model files
    required_files = [encoder, decoder, tokens]

    for file_path in required_files:
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required model file missing: {file_path}"
            )

        print(f"Verified: {file_path.name}")

    print("\nLoading Whisper Tiny INT8 model...")
    print("Provider: CPU")
    print("Language: English")
    print("Threads: 1")

    # Initialize recognizer
    recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(encoder),
        decoder=str(decoder),
        tokens=str(tokens),
        language="en",
        task="transcribe",
        num_threads=1,
        decoding_method="greedy_search",
        provider="cpu",
        debug=False
    )

    if recognizer is None:
        raise RuntimeError("Whisper recognizer initialization failed.")

    print("\nSUCCESS: Whisper model loaded successfully!")
    print("Recognizer type:", type(recognizer).__name__)
    print("Execution provider: CPU")

    return recognizer


if __name__ == "__main__":
    try:
        test_whisper_model()
    except Exception as error:
        print("\nMODEL TEST FAILED")
        print("Error:", error)
        raise
