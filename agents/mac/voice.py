
import io
import os
import subprocess
import tempfile

from pathlib import Path

import httpx
import numpy as np
import sounddevice as sd
import soundfile as sf

from dotenv import load_dotenv
from openai import OpenAI


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

SERVER_URL = os.getenv(
    "JARVIS_SERVER_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

ADMIN_TOKEN = os.getenv("JARVIS_ADMIN_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

SAMPLE_RATE = 16000
RECORD_SECONDS = 5


def record_audio():
    print("\nListening for 5 seconds. Speak now...")

    recording = sd.rec(
        int(RECORD_SECONDS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    audio = np.asarray(recording)

    audio_buffer = io.BytesIO()

    sf.write(
        audio_buffer,
        audio,
        SAMPLE_RATE,
        format="WAV",
        subtype="PCM_16"
    )

    audio_buffer.seek(0)
    audio_buffer.name = "jarvis_command.wav"

    return audio_buffer



def transcribe_audio(client, audio_buffer):
    transcription = client.audio.transcriptions.create(
        model="gpt-4o-mini-transcribe",
        file=audio_buffer,
        language="en",
        prompt=(
            "The speaker is controlling a personal AI assistant "
            "named Jarvis. Commands include: Jarvis open Chrome, "
            "open Google Chrome, open Finder, open Terminal, "
            "open Visual Studio Code, and what time is it. "
            "Transcribe English commands using English letters."
        )
    )

    return transcription.text.strip()



def speak(message):
    subprocess.run(
        ["say", message],
        check=False,
        timeout=20
    )


def send_command(command):
    response = httpx.post(
        f"{SERVER_URL}/jobs",
        headers={
            "X-Jarvis-Token": ADMIN_TOKEN
        },
        json={
            "command": command,
            "device": "macbook"
        },
        timeout=30
    )

    response.raise_for_status()
    return response.json()


def run_voice():
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is missing from .env"
        )

    if not ADMIN_TOKEN:
        raise RuntimeError(
            "JARVIS_ADMIN_TOKEN is missing from .env"
        )

    client = OpenAI(api_key=OPENAI_API_KEY)

    print("JARVIS Voice Client Ready")
    print("Press Enter to speak.")
    print("Type q and press Enter to quit.")

    while True:
        user_input = input("\nPress Enter to talk: ")

        if user_input.strip().lower() == "q":
            print("Voice client stopped.")
            break

        try:
            audio_buffer = record_audio()

            command = transcribe_audio(
                client,
                audio_buffer
            )

            print(f"You said: {command}")

            if not command:
                print("No speech detected.")
                continue

            if not command.lower().startswith("jarvis"):
                print(
                    "Command ignored. Start with Jarvis."
                )
                continue

            result = send_command(command)

            print("JARVIS response:", result)

            if result.get("status") == "pending":
                speak("Command received.")
            else:
                speak("I could not queue that command.")

        except KeyboardInterrupt:
            print("\nVoice client stopped.")
            break

        except Exception as error:
            print(f"Voice error: {error}")
            speak("Sorry, something went wrong.")


if __name__ == "__main__":
    run_voice()
