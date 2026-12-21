import os
import socket
import asyncio
import platform

from fastapi import FastAPI, Query
import httpx

from fastapi import HTTPException

app = FastAPI(title="ResilienceLab API")


@app.get("/")
def root():
    return {
        "service": "ResilienceLab API",
        "version": "1.0.1",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/info")
def info():
    return {
        "hostname": socket.gethostname(),
        "pid": os.getpid(),
        "architecture": platform.machine(),
        "environment": os.getenv("APP_ENV", "development")
    }


@app.get("/latency")
async def latency(
    seconds: float = Query(default=1, ge=0, le=10)
):
    await asyncio.sleep(seconds)

    return {
        "status": "completed",
        "delay_seconds": seconds
    }

WORKER_URL = os.getenv(
    "WORKER_URL",
    "http://worker:8001"
)


@app.get("/worker-health")
async def worker_health():
    try:
        async with httpx.AsyncClient(
            timeout=5.0
        ) as client:
            response = await client.get(
                f"{WORKER_URL}/health"
            )

            response.raise_for_status()
            return response.json()

    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Worker unavailable"
        )


@app.get("/process")
async def process(
    seconds: float = Query(default=1, ge=0, le=10)
):
    try:
        async with httpx.AsyncClient(
            timeout=5.0
        ) as client:
            response = await client.get(
                f"{WORKER_URL}/process",
                params={"seconds": seconds}
            )

            response.raise_for_status()
            return response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Worker request timed out"
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Worker unavailable"
        )

@app.get("/records")
async def records():
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{WORKER_URL}/records"
            )

            response.raise_for_status()
            return response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Worker request timed out"
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Records unavailable"
        )


@app.get("/worker-ready")
async def worker_ready():
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{WORKER_URL}/ready"
            )

            response.raise_for_status()
            return response.json()

    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Worker not ready"
        )