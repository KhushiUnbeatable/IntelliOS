
import array
import math
import sys
import time

import sounddevice as sd


SAMPLE_RATE = 16000
WINDOW_SIZE = 512
TEST_DURATION = 20


def calculate_rms(audio_bytes):

    samples = array.array("h")
    samples.frombytes(audio_bytes)

    if sys.byteorder != "little":
        samples.byteswap()

    if not samples:
        return 0.0

    squared_sum = sum(
        sample * sample for sample in samples
    )

    rms = math.sqrt(squared_sum / len(samples))

    return rms / 32768.0


def main():

    print("=" * 50)
    print("INTELLIOS AUTOMATIC MICROPHONE LISTENING TEST")
    print("=" * 50)

    device = sd.query_devices(kind="input")

    print("\nMicrophone:", device["name"])
    print("Sample rate:", SAMPLE_RATE, "Hz")
    print("Listening duration:", TEST_DURATION, "seconds")

    print("\nIntelliOS is automatically listening...")
    print("Speak naturally to test microphone capture.")
    print("No Enter key required.")

    start_time = time.time()
    last_display_time = start_time

    total_windows = 0
    total_overflows = 0
    rms_values = []

    try:

        with sd.RawInputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="int16",
            blocksize=WINDOW_SIZE
        ) as stream:

            while time.time() - start_time < TEST_DURATION:

                audio_bytes, overflowed = stream.read(WINDOW_SIZE)

                if overflowed:
                    total_overflows += 1

                rms = calculate_rms(audio_bytes)

                rms_values.append(rms)
                total_windows += 1

                current_time = time.time()

                if current_time - last_display_time >= 1:

                    elapsed = current_time - start_time

                    print(
                        f"Listening... {elapsed:05.1f}s | "
                        f"Audio RMS: {rms:.5f}"
                    )

                    last_display_time = current_time

    except KeyboardInterrupt:

        print("\nMicrophone test stopped manually.")

    except Exception as error:

        print("\nMICROPHONE TEST FAILED")
        print("Error:", error)
        return

    if not rms_values:
        print("\nNo audio data received.")
        return

    duration = time.time() - start_time

    print("\n" + "=" * 50)
    print("MICROPHONE TEST RESULTS")
    print("=" * 50)

    print("Recording duration:", round(duration, 2), "seconds")
    print("Audio windows captured:", total_windows)
    print("Average RMS:", round(sum(rms_values) / len(rms_values), 5))
    print("Maximum RMS:", round(max(rms_values), 5))
    print("Minimum RMS:", round(min(rms_values), 5))
    print("Audio overflows:", total_overflows)

    print("\nAutomatic microphone listening test completed.")


if __name__ == "__main__":
    main()
