
import asyncio
from unittest.mock import patch

import pytest

from server.app.main import monitor_stale_jobs


@pytest.mark.anyio
async def test_monitor_interrupts_stale_jobs():
    async def immediate_sleep(_seconds):
        return None

    with (
        patch(
            "server.app.main.asyncio.sleep",
            side_effect=immediate_sleep
        ),
        patch(
            "server.app.main.asyncio.to_thread",
            side_effect=[
                1,
                asyncio.CancelledError()
            ]
        ) as mock_thread
    ):
        with pytest.raises(asyncio.CancelledError):
            await monitor_stale_jobs()

        assert mock_thread.call_count == 2
        mock_thread.assert_any_call(
            __import__(
                "server.app.main",
                fromlist=["interrupt_stale_jobs"]
            ).interrupt_stale_jobs,
            timeout_seconds=120
        )
