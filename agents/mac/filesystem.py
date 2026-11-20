
import os
import subprocess
from pathlib import Path


HOME = Path.home().resolve()

SEARCH_ROOTS = [
    HOME / "Projects",
    HOME / "Desktop",
    HOME / "Documents",
    HOME / "Downloads",
]

SKIP_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".Trash",
    "Library",
    "dist",
    "build",
}


def is_accessible(path):
    """Check whether the current user can access a path."""
    try:
        path = Path(path).expanduser().resolve(strict=True)
        return os.access(path, os.R_OK)
    except (OSError, RuntimeError):
        return False


def search_files(query, limit=30):
    """Search indexed Mac files using Spotlight."""
    query = query.strip()

    if not query:
        return []

    try:
        result = subprocess.run(
            ["mdfind", "-name", query],
            capture_output=True,
            text=True,
            check=True,
            timeout=15
        )

        paths = result.stdout.splitlines()

        matches = []

        for item in paths:
            path = Path(item)

            if is_accessible(path):
                matches.append({
                    "name": path.name,
                    "path": str(path),
                    "type": (
                        "directory"
                        if path.is_dir()
                        else "file"
                    )
                })

            if len(matches) >= limit:
                break

        return matches

    except (OSError, subprocess.SubprocessError):
        return []


def search_local_files(query, limit=30):
    """Fallback search within common user directories."""
    query = query.casefold().strip()

    if not query:
        return []

    matches = []

    for search_root in SEARCH_ROOTS:
        if not search_root.is_dir():
            continue

        for root, dirs, files in os.walk(search_root):
            dirs[:] = [
                name for name in dirs
                if name not in SKIP_DIRECTORIES
                and not name.startswith(".")
            ]

            for name in dirs + files:
                if query not in name.casefold():
                    continue

                path = Path(root) / name

                if not is_accessible(path):
                    continue

                matches.append({
                    "name": name,
                    "path": str(path),
                    "type": (
                        "directory"
                        if path.is_dir()
                        else "file"
                    )
                })

                if len(matches) >= limit:
                    return matches

    return matches



# Standard folders belonging to the current Mac user.
# These are aliases, not a list of installed applications.
USER_FOLDERS = {
    "download": "Downloads",
    "downloads": "Downloads",
    "document": "Documents",
    "documents": "Documents",
    "desktop": "Desktop",
    "picture": "Pictures",
    "pictures": "Pictures",
    "movie": "Movies",
    "movies": "Movies",
    "music": "Music",
    "home": "",
    "home directory": "",
    "~": "",
}


def resolve_user_folder(query):
    if not isinstance(query, str):
        return None

    normalized = query.strip().lower()

    if normalized not in USER_FOLDERS:
        return None

    folder_name = USER_FOLDERS[normalized]
    target = Path.home() / folder_name

    if not target.is_dir():
        return None

    if not os.access(target, os.R_OK):
        return None

    return {
        "name": target.name,
        "path": str(target.resolve()),
        "type": "directory"
    }





def find_files(query, limit=30):
    if not isinstance(query, str) or not query.strip():
        return []

    folder = resolve_user_folder(query)

    if folder is not None:
        return [folder]

    results = search_files(query, max(limit * 3, 60))

    if not results:
        results = search_local_files(
            query,
            max(limit * 3, 60)
        )

    return rank_file_matches(results, query)[:limit]




def open_file(path):
    """Open a selected existing file using macOS."""
    try:
        target = Path(path).expanduser().resolve(strict=True)

        if not is_accessible(target):
            return {
                "success": False,
                "error": "File is not accessible"
            }

        subprocess.run(
            ["open", str(target)],
            check=True,
            timeout=15
        )

        return {
            "success": True,
            "path": str(target)
        }

    except (OSError, subprocess.SubprocessError) as error:
        return {
            "success": False,
            "error": str(error)
        }


def inspect_file(path, max_bytes=20000):
    """Read a small text file safely."""
    try:
        target = Path(path).expanduser().resolve(strict=True)

        if not target.is_file():
            return {
                "success": False,
                "error": "Not a file"
            }

        if not is_accessible(target):
            return {
                "success": False,
                "error": "File is not accessible"
            }

        if target.stat().st_size > max_bytes:
            return {
                "success": False,
                "error": "File is too large for inspection"
            }

        content = target.read_text(encoding="utf-8")

        return {
            "success": True,
            "path": str(target),
            "content": content
        }

    except (OSError, UnicodeError) as error:
        return {
            "success": False,
            "error": str(error)
        }





def rank_file_matches(matches, query):
    """
    Prefer exact filename matches and user files
    over unrelated system results.
    """

    query = query.strip().lower()
    home = Path.home().resolve()

    def score(item):
        path = Path(item["path"])
        name = item["name"].lower()

        points = 0

        if name == query:
            points += 100

        elif name.startswith(query):
            points += 50

        elif query in name:
            points += 20

        try:
            path.relative_to(home)
            points += 30
        except ValueError:
            pass

        if "/System/" in str(path):
            points -= 100

        if "/Library/" in str(path):
            points -= 50

        return points

    return sorted(
        matches,
        key=score,
        reverse=True
    )
