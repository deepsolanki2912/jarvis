
import subprocess


def speak(text: str):
    """
    Speak a short response using macOS speech.
    """

    if not isinstance(text, str) or not text.strip():
        return

    subprocess.run(
        ["say", text.strip()],
        check=False,
        timeout=45
    )
