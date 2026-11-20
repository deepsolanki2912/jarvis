
import os
import time
import subprocess
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from .app_discovery import open_installed_app
from .filesystem import find_files, open_file, inspect_file

from .responses import build_response
from .speech import speak

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

SERVER_URL = os.getenv(
    "JARVIS_SERVER_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

MAC_TOKEN = os.getenv("JARVIS_MAC_TOKEN", "")

POLL_INTERVAL = 3

ALLOWED_APPS = {
    "chrome": "Google Chrome",
    "vscode": "Visual Studio Code",
    "terminal": "Terminal",
    "finder": "Finder",
}



def execute_job(job):
    action = job.get("action")
    payload = job.get("payload") or {}

    if action == "open_app":
        app_name = payload.get("app")

        if not isinstance(app_name, str) or not app_name.strip():
            return {
                "status": "failed",
                "result": {
                    "error": "Application name is missing"
                }
            }

        outcome = open_installed_app(app_name)

        if outcome["success"]:
            return {
                "status": "completed",
                "result": {
                    "message": f"Opened {outcome['app']}",
                    "app": outcome["app"]
                }
            }

        return {
            "status": "failed",
            "result": {
                "error": outcome["error"]
            }
        }

    if action == "get_time":
        from datetime import datetime

        return {
            "status": "completed",
            "result": {
                "time": datetime.now().astimezone().isoformat()
            }
        }

    
    
    if action in {"find_files", "open_file", "inspect_file"}:
        query = payload.get("query", "")

        if not isinstance(query, str) or not query.strip():
            return {
                "status": "failed",
                "result": {
                    "error": "File search query is missing"
                }
            }

        matches = find_files(query)

        if not matches:
            return {
                "status": "failed",
                "result": {
                    "error": f"No files found for: {query}"
                }
            }

        if action == "find_files":
            return {
                "status": "completed",
                "result": {
                    "matches": matches
                }
            }

        # Opening or inspecting requires one unambiguous match.
        if len(matches) != 1:
            return {
                "status": "failed",
                "result": {
                    "error": "Multiple files matched. Be more specific.",
                    "matches": matches
                }
            }

        selected = matches[0]

        if action == "open_file":
            outcome = open_file(selected["path"])
        else:
            outcome = inspect_file(selected["path"])

        return {
            "status": (
                "completed" if outcome["success"] else "failed"
            ),
            "result": outcome
        }


    # This must remain inside execute_job(),
    # but outside the filesystem action block.
    return {
        "status": "failed",
        "result": {
            "error": f"Unsupported action: {action}"
        }
    }




def run_agent():
    if not MAC_TOKEN:
        raise RuntimeError(
            "JARVIS_MAC_TOKEN is missing from .env"
        )

    headers = {
        "X-Jarvis-Token": MAC_TOKEN
    }

    print("JARVIS Mac Agent started")
    print(f"Server: {SERVER_URL}")
    print("Waiting for jobs... Press Ctrl+C to stop.")

    with httpx.Client(
        base_url=SERVER_URL,
        headers=headers,
        timeout=15
    ) as client:

        registration = client.post(
            "/agents/macbook/register",
            json={
                "device_name": "My MacBook",
                "platform": "macos"
            }
        )
        registration.raise_for_status()

        print("MacBook registered successfully")

        last_heartbeat = 0

        while True:
            
            try:
                current_time = time.monotonic()

                if current_time - last_heartbeat >= 10:
                    heartbeat = client.post(
                        "/agents/macbook/heartbeat"
                    )
                    heartbeat.raise_for_status()

                    last_heartbeat = current_time
                response = client.get(
                    "/agents/macbook/jobs/next"
                )
                response.raise_for_status()

                job = response.json().get("job")

                if job:
                    print(
                        f"Received job: {job['id']} "
                        f"({job['action']})"
                    )

                    outcome = execute_job(job)

                    reply = build_response(job, outcome)

                    print("JARVIS:", reply)

                    try:
                        speak(reply)
                    except Exception as exc:
                        print("Speech error:", exc)

                    result_response = client.post(
                        f"/agents/macbook/jobs/{job['id']}/result",
                        json=outcome
                    )
                    result_response.raise_for_status()

                    print(
                        f"Job {job['id']}: "
                        f"{outcome['status']}"
                    )

            except httpx.HTTPStatusError as error:
                print(
                    f"Server rejected request: "
                    f"{error.response.status_code}"
                )

            except httpx.RequestError as error:
                print(f"Connection error: {error}")

            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    try:
        run_agent()
    except KeyboardInterrupt:
        print("\nJARVIS Mac Agent stopped")
