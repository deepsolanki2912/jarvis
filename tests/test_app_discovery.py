
from pathlib import Path
from unittest.mock import patch

from agents.mac.app_discovery import (
    find_app,
    open_installed_app
)


TEST_APPS = [
    {
        "name": "Google Chrome",
        "path": "/Applications/Google Chrome.app"
    },
    {
        "name": "Antigravity",
        "path": "/Applications/Antigravity.app"
    },
    {
        "name": "Calculator",
        "path": "/System/Applications/Calculator.app"
    }
]


def test_exact_match():
    app = find_app("Antigravity", TEST_APPS)

    assert app["name"] == "Antigravity"


def test_case_insensitive_match():
    app = find_app("google chrome", TEST_APPS)

    assert app["name"] == "Google Chrome"


def test_partial_match():
    app = find_app("Google", TEST_APPS)

    assert app["name"] == "Google Chrome"


def test_unknown_app():
    app = find_app("Completely Unknown App", TEST_APPS)

    assert app is None


def test_open_discovered_app():
    with (
        patch(
            "agents.mac.app_discovery.discover_apps",
            return_value=TEST_APPS
        ),
        patch(
            "agents.mac.app_discovery.Path.is_dir",
            return_value=True
        ),
        patch(
            "agents.mac.app_discovery.subprocess.run"
        ) as mock_run
    ):
        result = open_installed_app("Antigravity")

    assert result["success"] is True

    mock_run.assert_called_once_with(
        ["open", "-a", "/Applications/Antigravity.app"],
        check=True,
        timeout=15
    )




def test_chrome_never_matches_home():
    apps = [
        {
            "name": "Home",
            "path": "/System/Applications/Home.app"
        },
        {
            "name": "Google Chrome",
            "path": "/Applications/Google Chrome.app"
        }
    ]

    result = find_app("chrome", apps)

    assert result is not None
    assert result["name"] == "Google Chrome"
