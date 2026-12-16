import os
import socket
import asyncio
import platform

from fastapi import FastAPI, Query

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