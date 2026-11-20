
from pathlib import Path


def build_response(job, execution):
    """
    Build a natural-language response from
    the actual execution result.

    Never claim success unless the agent
    reports status='completed'.
    """

    action = job.get("action")
    payload = job.get("payload") or {}

    status = execution.get("status")
    result = execution.get("result") or {}

    if status != "completed":
        matches = result.get("matches")

        if matches:
            names = [
                item.get("name", "unknown")
                for item in matches[:5]
            ]

            return (
                "Sir, I found multiple matching files: "
                + ", ".join(names)
                + ". Please be more specific."
            )

        error = result.get("error", "Unknown error")

        return f"Sir, I couldn't complete that request. {error}"

    if action == "open_app":
        app = result.get(
            "app",
            payload.get("app", "the application")
        )

        return f"Sir, I've opened {app}."

    if action == "get_time":
        from datetime import datetime

        raw_time = result.get("time")

        if raw_time:
            try:
                parsed = datetime.fromisoformat(raw_time)
                return (
                    "Sir, the current time is "
                    + parsed.strftime("%I:%M %p").lstrip("0")
                    + "."
                )
            except ValueError:
                pass

        return "Sir, I couldn't determine the current time."

    if action == "find_files":
        matches = result.get("matches") or []

        if not matches:
            return "Sir, I couldn't find any matching files."

        count = len(matches)
        names = [m.get("name", "unknown") for m in matches[:3]]

        return (
            f"Sir, I found {count} matching items. "
            + "The first results are "
            + ", ".join(names)
            + "."
        )

    if action == "open_file":
        path = result.get("path")

        if path:
            name = Path(path).name
            return f"Sir, I've opened {name}."

        return "Sir, the file was opened successfully."

    if action == "inspect_file":
        path = result.get("path")

        if path:
            name = Path(path).name
            return (
                f"Sir, I've read {name}. "
                "The contents are available in the job result."
            )

        return "Sir, the file was read successfully."

    return "Sir, the request was completed."
