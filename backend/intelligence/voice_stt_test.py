
from pathlib import Path
import array
import sys
import time
import math

import sounddevice as sd
import sherpa_onnx


RECORDING_SECONDS = 5
SILENCE_THRESHOLD = 0.005
CLIPPING_THRESHOLD = 0.999


def load_recognizer():
    project_root = Path(__file__).resolve().parents[2]
    model_dir = project_root / "models" / "sherpa-onnx-whisper-tiny"

    encoder = model_dir / "tiny-encoder.int8.onnx"
    decoder = model_dir / "tiny-decoder.int8.onnx"
    tokens = model_dir / "tiny-tokens.txt"

    for model_file in (encoder, decoder, tokens):
        if not model_file.is_file():
            raise FileNotFoundError(
                f"Required model file not found: {model_file}"
            )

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

    return recognizer


def record_audio():
    audio_data = bytearray()

    device_info = sd.query_devices(kind="input")
    source_rate = int(device_info["default_samplerate"])

    print("\nMicrophone:", device_info["name"])
    print("Input sample rate:", source_rate)

    def callback(indata, frames, time_info, status):
        audio_data.extend(indata)

        if status:
            print("Audio warning:", status)

    input("\nPress Enter to start recording...")
    print(f"Speak clearly in English for {RECORDING_SECONDS} seconds...")

    with sd.RawInputStream(
        samplerate=source_rate,
        channels=1,
        dtype="int16",
        callback=callback
    ):
        time.sleep(RECORDING_SECONDS)

    samples = array.array("h")
    samples.frombytes(audio_data)

    if sys.byteorder != "little":
        samples.byteswap()

    if not samples:
        raise RuntimeError("No microphone audio received.")

    waveform = [
        sample / 32768.0
        for sample in samples
    ]

    return waveform, source_rate


def analyze_audio(waveform, sample_rate):
    if not waveform:
        raise ValueError("Cannot analyze an empty waveform.")

    total_samples = len(waveform)
    duration = total_samples / sample_rate

    squared_sum = sum(sample * sample for sample in waveform)
    rms = math.sqrt(squared_sum / total_samples)

    peak = max(abs(sample) for sample in waveform)

    silence_count = sum(
        1 for sample in waveform
        if abs(sample) < SILENCE_THRESHOLD
    )

    clipping_count = sum(
        1 for sample in waveform
        if abs(sample) >= CLIPPING_THRESHOLD
    )

    silence_percentage = (silence_count / total_samples) * 100
    clipping_percentage = (clipping_count / total_samples) * 100

    rms_dbfs = (
        20 * math.log10(rms)
        if rms > 0 else float("-inf")
    )

    peak_dbfs = (
        20 * math.log10(peak)
        if peak > 0 else float("-inf")
    )

    return {
        "sample_rate": sample_rate,
        "total_samples": total_samples,
        "duration_seconds": round(duration, 2),
        "rms": round(rms, 5),
        "rms_dbfs": round(rms_dbfs, 2),
        "peak": round(peak, 5),
        "peak_dbfs": round(peak_dbfs, 2),
        "silence_percentage": round(silence_percentage, 2),
        "clipping_percentage": round(clipping_percentage, 4)
    }


def display_audio_diagnostics(diagnostics):
    print("\n" + "=" * 45)
    print("AUDIO DIAGNOSTICS")
    print("=" * 45)

    print("Sample rate:", diagnostics["sample_rate"], "Hz")
    print("Total samples:", diagnostics["total_samples"])
    print("Duration:", diagnostics["duration_seconds"], "seconds")

    print("\nSignal measurements:")
    print("RMS:", diagnostics["rms"])
    print("RMS level:", diagnostics["rms_dbfs"], "dBFS")
    print("Peak:", diagnostics["peak"])
    print("Peak level:", diagnostics["peak_dbfs"], "dBFS")

    print("\nAudio quality indicators:")
    print("Near-silence:", diagnostics["silence_percentage"], "%")
    print("Clipping:", diagnostics["clipping_percentage"], "%")

    if diagnostics["rms"] < 0.01:
        print("\nWarning: Audio signal level is very low.")

    if diagnostics["clipping_percentage"] > 0:
        print("Warning: Possible audio clipping detected.")

    if diagnostics["silence_percentage"] > 80:
        print("Warning: Recording contains a high amount of near-silence.")

    print("\nDiagnostics completed.")


def transcribe_audio(recognizer, waveform, sample_rate):
    if not waveform:
        raise ValueError("Audio waveform is empty.")

    stream = recognizer.create_stream()

    # Sherpa-ONNX internally resamples when required.
    stream.accept_waveform(sample_rate, waveform)

    recognizer.decode_stream(stream)

    return stream.result.text.strip()


def main():
    print("=" * 45)
    print("INTELLIOS OFFLINE SPEECH-TO-TEXT TEST")
    print("=" * 45)

    print("\nLoading Whisper model...")
    recognizer = load_recognizer()
    print("Whisper model loaded.")

    waveform, source_rate = record_audio()

    diagnostics = analyze_audio(waveform, source_rate)
    display_audio_diagnostics(diagnostics)

    print("\nTranscribing audio...")
    recognized_text = transcribe_audio(
        recognizer,
        waveform,
        source_rate
    )

    print("\n" + "=" * 45)
    print("RECOGNIZED TEXT")
    print("=" * 45)

    print(
        recognized_text
        if recognized_text
        else "[No speech recognized]"
    )

    print("\nSpeech-to-text test completed.")


if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        print("\nVOICE TEST FAILED")
        print("Error:", error)
        raise
