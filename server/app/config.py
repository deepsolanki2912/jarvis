
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME = "JARVIS Ultimate"
    APP_VERSION = "0.1.0"

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    ADMIN_TOKEN = os.getenv("JARVIS_ADMIN_TOKEN", "")
    MAC_TOKEN = os.getenv("JARVIS_MAC_TOKEN", "")

settings = Settings()
