
"""
IntelliOS - Offline Text-to-Speech Engine

Uses Windows System.Speech (SAPI) for offline speech.
Default voice: Microsoft Zira Desktop.
"""

import base64
import platform
import shutil
import subprocess
import threading


DEFAULT_VOICE = "Microsoft Zira Desktop"
DEFAULT_RATE = 0
DEFAULT_VOLUME = 100


def speak_text(
    text,
    voice_name=DEFAULT_VOICE,
    rate=DEFAULT_RATE,
    volume=DEFAULT_VOLUME,
    async_mode=False,
    on_start=None,
    on_end=None
):
    """
    Convert text into speech using an installed Windows voice (SAPI).
    Can run synchronously or asynchronously with state callbacks.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Speech text cannot be empty.")

    if not isinstance(voice_name, str) or not voice_name.strip():
        raise ValueError("Voice name cannot be empty.")

    if not isinstance(rate, int) or isinstance(rate, bool):
        raise ValueError("Rate must be an integer between -10 and 10.")

    if not -10 <= rate <= 10:
        raise ValueError("Rate must be between -10 and 10.")

    if not isinstance(volume, int) or isinstance(volume, bool):
        raise ValueError("Volume must be an integer between 0 and 100.")

    if not 0 <= volume <= 100:
        raise ValueError("Volume must be between 0 and 100.")

    if platform.system() != "Windows":
        raise OSError("Windows operating system is required.")

    def _execute_speech():
        if callable(on_start):
            try:
                on_start()
            except Exception:
                pass

        powershell = shutil.which("powershell.exe")

        if not powershell:
            raise FileNotFoundError(
                "Windows PowerShell was not found."
            )

        # Encode user-provided text and voice name safely.
        text_encoded = base64.b64encode(
            text.encode("utf-8")
        ).decode("ascii")

        voice_encoded = base64.b64encode(
            voice_name.encode("utf-8")
        ).decode("ascii")

        script = f"""
$ErrorActionPreference = 'Stop'
$synth = $null

try {{
    Add-Type -AssemblyName System.Speech

    $text = [Text.Encoding]::UTF8.GetString(
        [Convert]::FromBase64String('{text_encoded}')
    )

    $voiceName = [Text.Encoding]::UTF8.GetString(
        [Convert]::FromBase64String('{voice_encoded}')
    )

    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer

    try {{
        $synth.SelectVoice($voiceName)
    }} catch {{
        # Fallback to default installed voice if preferred voice is not found
    }}

    $synth.Rate = {rate}
    $synth.Volume = {volume}

    $synth.Speak($text)

}} catch {{
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1

}} finally {{
    if ($null -ne $synth) {{
        $synth.Dispose()
    }}
}}
"""

        encoded_script = base64.b64encode(
            script.encode("utf-16le")
        ).decode("ascii")

        try:
            result = subprocess.run(
                [
                    powershell,
                    "-NoProfile",
                    "-NonInteractive",
                    "-EncodedCommand",
                    encoded_script
                ],
                capture_output=True,
                text=True,
                timeout=120,
                check=False
            )

        except subprocess.TimeoutExpired:
            raise RuntimeError("Text-to-speech operation timed out.")
        finally:
            if callable(on_end):
                try:
                    on_end()
                except Exception:
                    pass

        if result.returncode != 0:
            error_message = result.stderr.strip()

            raise RuntimeError(
                error_message or "Windows speech synthesis failed."
            )

        return {
            "success": True,
            "voice": voice_name,
            "message": "Speech completed successfully."
        }

    if async_mode:
        thread = threading.Thread(target=_execute_speech, daemon=True)
        thread.start()
        return {
            "success": True,
            "voice": voice_name,
            "message": "Speech started asynchronously.",
            "thread": thread
        }
    else:
        return _execute_speech()


def main():

    print("=" * 50)
    print("INTELLIOS OFFLINE TTS ENGINE TEST")
    print("=" * 50)

    test_text = (
        "Hello! I am IntelliOS. "
        "Your offline voice assistant is ready. "
        "Your current CPU monitoring system is available."
    )

    print("\nSelected voice:", DEFAULT_VOICE)
    print("Speaking test message...")

    result = speak_text(test_text)

    print("\nTTS RESULT:")
    print(result)

    print("\nOffline TTS test completed.")


if __name__ == "__main__":
    main()
