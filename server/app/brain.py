
import json

from openai import OpenAI

from .config import settings


ALLOWED_APPS = {
    "chrome",
    "vscode",
    "terminal",
    "finder",
}

SYSTEM_PROMPT = """
You are JARVIS, a personal AI assistant.

Your task is to interpret user commands into one
of these supported actions:

1. open_app
2. get_time
3. unsupported

For open_app, only these app names are allowed:
chrome, vscode, terminal, finder.

Return only a JSON object:

{
  "action": "open_app|get_time|unsupported",
  "app": "chrome|vscode|terminal|finder|null"
}

Rules:
- Never generate shell commands.
- Never execute anything.
- Never claim a command has been completed.
- If a request is outside supported capabilities,
  return unsupported.
"""


def interpret_command(command: str) -> dict:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not configured")

    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": command},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    content = response.choices[0].message.content

    if not content:
        return {"action": "unsupported", "app": None}

    result = json.loads(content)

    action = result.get("action")
    app = result.get("app")

    if action == "open_app" and app in ALLOWED_APPS:
        return {"action": "open_app", "app": app}

    if action == "get_time":
        return {"action": "get_time", "app": None}

    return {"action": "unsupported", "app": None}
