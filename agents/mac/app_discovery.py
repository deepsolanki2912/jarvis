
import difflib
import os
import subprocess
from pathlib import Path


APP_DIRECTORIES = [
    Path("/Applications"),
    Path("/System/Applications"),
    Path("/System/Applications/Utilities"),
    Path.home() / "Applications",
]


def discover_apps():
    """Discover installed macOS applications."""
    apps = {}
    visited = set()

    for directory in APP_DIRECTORIES:
        if not directory.is_dir():
            continue

        for root, dirs, files in os.walk(directory):
            root_path = Path(root)

            # Do not traverse application bundle contents.
            app_dirs = [
                name for name in dirs
                if name.lower().endswith(".app")
            ]

            for app_dir in app_dirs:
                app_path = root_path / app_dir

                try:
                    resolved = app_path.resolve(strict=True)
                except (OSError, RuntimeError):
                    continue

                if not resolved.is_dir():
                    continue

                resolved_str = str(resolved)

                if resolved_str in visited:
                    continue

                visited.add(resolved_str)

                name = app_path.stem

                apps.setdefault(
                    name.casefold(),
                    {
                        "name": name,
                        "path": str(app_path)
                    }
                )

            dirs[:] = [
                name for name in dirs
                if not name.lower().endswith(".app")
                and not name.startswith(".")
            ]

    return sorted(
        apps.values(),
        key=lambda app: app["name"].casefold()
    )



import re
import difflib


def normalize_app_name(name):
    name = name.casefold().strip()
    name = re.sub(r"[^a-z0-9]+", " ", name)
    return " ".join(name.split())


def find_app(query, apps=None):
    if apps is None:
        apps = discover_apps()

    query = normalize_app_name(query)

    if not query:
        return None

    candidates = []

    for app in apps:
        name = normalize_app_name(app["name"])

        if name == query:
            score = 1.0

        elif query in name.split():
            score = 0.95

        elif name.startswith(query + " "):
            score = 0.90

        elif query in name:
            score = 0.85

        else:
            score = difflib.SequenceMatcher(
                None,
                query,
                name
            ).ratio()

        if score >= 0.75:
            candidates.append((score, app))

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item[0],
        reverse=True
    )

    best_score, best_app = candidates[0]

    if len(candidates) > 1:
        second_score = candidates[1][0]

        if best_score - second_score < 0.10:
            return None

    return best_app



def open_installed_app(query):
    """Open an installed app without using a shell."""
    apps = discover_apps()
    app = find_app(query, apps)

    if app is None:
        return {
            "success": False,
            "error": (
                f"No unique installed application matched: {query}"
            )
        }

    path = Path(app["path"])

    # Revalidate the discovered bundle before launching.
    if not path.is_dir() or path.suffix.lower() != ".app":
        return {
            "success": False,
            "error": "Application is no longer available"
        }

    try:
        subprocess.run(
            ["open", "-a", str(path)],
            check=True,
            timeout=15
        )

        return {
            "success": True,
            "app": app["name"],
            "path": str(path)
        }

    except (subprocess.SubprocessError, OSError) as error:
        return {
            "success": False,
            "error": str(error)
        }
