
from fastapi import HTTPException
from .brain import interpret_command
from fastapi import FastAPI, Depends
from pydantic import BaseModel, Field

from .security import require_admin

from contextlib import asynccontextmanager
from .security import require_mac
from .database import (
    initialize_database,
    create_job,
    get_job,
    claim_next_job,
    complete_job,
    register_device,
    update_heartbeat,
    get_device,
    list_devices,
    list_jobs, interrupt_stale_jobs
)


from datetime import datetime, timezone, timedelta

import asyncio
import logging

from contextlib import suppress




logger = logging.getLogger(__name__)


async def monitor_stale_jobs():
    while True:
        await asyncio.sleep(30)

        try:
            interrupted = await asyncio.to_thread(
                interrupt_stale_jobs,
                timeout_seconds=120
            )

            if interrupted:
                logger.warning(
                    "Marked %s stale jobs as interrupted",
                    interrupted
                )

        except Exception:
            logger.exception("Job recovery monitor failed")




@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()

    monitor_task = asyncio.create_task(
        monitor_stale_jobs()
    )

    try:
        yield
    finally:
        monitor_task.cancel()

        with suppress(asyncio.CancelledError):
            await monitor_task


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     initialize_database()
#     yield

app = FastAPI(
    title="JARVIS Ultimate",
    version="0.1.0",
    description="Cloud-first personal AI assistant",
    lifespan=lifespan
)



class CommandRequest(BaseModel):
    command: str = Field(min_length=1, max_length=500)
    device: str = "macbook"


@app.get("/")
def home():
    return {
        "assistant": "JARVIS",
        "version": "0.1.0",
        "status": "online"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "jarvis-core"
    }


@app.post("/command", dependencies=[Depends(require_admin)])
def receive_command(request: CommandRequest):
    return {
        "command": request.command,
        "device": request.device,
        "status": "received",
        "message": "Command accepted. Execution is not enabled yet."
    }



@app.post("/interpret", dependencies=[Depends(require_admin)])
def interpret(request: CommandRequest):
    try:
        decision = interpret_command(request.command)

        return {
            "command": request.command,
            "device": request.device,
            "decision": decision
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="AI interpretation unavailable"
        )




class JobResult(BaseModel):
    status: str
    result: dict = {}


@app.post("/jobs", dependencies=[Depends(require_admin)])
def submit_job(request: CommandRequest):
    if request.device != "macbook":
        raise HTTPException(
            status_code=400,
            detail="Unsupported device"
        )

    try:
        decision = interpret_command(request.command)
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="AI interpretation unavailable"
        )

    if decision["action"] == "unsupported":
        raise HTTPException(
            status_code=400,
            detail="Unsupported command"
        )

    job_id = create_job(
        device_id=request.device,
        action=decision["action"],
        # payload={
        #     "app": decision.get("app")
        # }

        payload = {
            key: value
            for key, value in decision.items()
            if key != "action"
        }
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "decision": decision
    }




@app.get(
    "/jobs/history",
    dependencies=[Depends(require_admin)]
)
def job_history(
    limit: int = 50,
    device_id: str | None = None
):
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100"
        )

    jobs = list_jobs(
        limit=limit,
        device_id=device_id
    )

    return {
        "count": len(jobs),
        "jobs": jobs
    }


@app.get("/jobs/{job_id}", dependencies=[Depends(require_admin)])
def job_status(job_id: str):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return job


@app.get(
    "/agents/macbook/jobs/next",
    dependencies=[Depends(require_mac)]
)
def next_mac_job():
    job = claim_next_job("macbook")
    return {"job": job}


@app.post(
    "/agents/macbook/jobs/{job_id}/result",
    dependencies=[Depends(require_mac)]
)
def mac_job_result(job_id: str, request: JobResult):
    if request.status not in {"completed", "failed"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid job status"
        )

    updated = complete_job(
        job_id,
        "macbook",
        request.status,
        request.result
    )

    if not updated:
        raise HTTPException(
            status_code=409,
            detail="Job cannot be completed"
        )

    return {"success": True}





class DeviceRegistration(BaseModel):
    device_name: str = Field(min_length=1, max_length=100)
    platform: str = Field(min_length=1, max_length=30)


@app.post(
    "/agents/macbook/register",
    dependencies=[Depends(require_mac)]
)
def register_mac(request: DeviceRegistration):
    register_device(
        device_id="macbook",
        device_name=request.device_name,
        platform=request.platform
    )

    return {
        "success": True,
        "device_id": "macbook"
    }


@app.post(
    "/agents/macbook/heartbeat",
    dependencies=[Depends(require_mac)]
)
def mac_heartbeat():
    updated = update_heartbeat("macbook")

    if not updated:
        raise HTTPException(
            status_code=404,
            detail="Device not registered"
        )

    return {
        "success": True,
        "device_id": "macbook"
    }


@app.get(
    "/devices",
    dependencies=[Depends(require_admin)]
)
def get_devices():
    devices = list_devices()
    now = datetime.now(timezone.utc)

    for device in devices:
        last_seen = device.get("last_seen")

        if not last_seen:
            device["status"] = "offline"
            continue

        try:
            seen_at = datetime.fromisoformat(last_seen)

            if (
                seen_at.tzinfo is None
                or now - seen_at > timedelta(seconds=30)
                or seen_at > now + timedelta(seconds=5)
            ):
                device["status"] = "offline"
            else:
                device["status"] = "online"
        except ValueError:
            device["status"] = "offline"

    return {"devices": devices}








@app.post(
    "/jobs/recover",
    dependencies=[Depends(require_admin)]
)
def recover_jobs():
    interrupted = interrupt_stale_jobs(
        timeout_seconds=120
    )

    return {
        "success": True,
        "interrupted_jobs": interrupted,
        "message": "Stale jobs marked interrupted"
    }
