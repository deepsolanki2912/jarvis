
import os
import time
import subprocess
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv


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
        mac_app = ALLOWED_APPS.get(app_name)

        if not mac_app:
            return {
                "status": "failed",
                "result": {
                    "error": "Application is not allowed"
                }
            }

        try:
            subprocess.run(
                ["open", "-a", mac_app],
                check=True,
                timeout=15
            )

            return {
                "status": "completed",
                "result": {
                    "message": f"Opened {mac_app}"
                }
            }

        except (subprocess.CalledProcessError,
                subprocess.TimeoutExpired) as error:
            return {
                "status": "failed",
                "result": {
                    "error": str(error)
                }
            }

    if action == "get_time":
        return {
            "status": "completed",
            "result": {
                "time": datetime.now().astimezone().isoformat()
            }
        }

    return {
        "status": "failed",
        "result": {
            "error": "Unsupported action"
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
