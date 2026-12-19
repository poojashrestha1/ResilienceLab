import os
import socket
import asyncio

from fastapi import FastAPI, Query

app = FastAPI(title="ResilienceLab Worker")


@app.get("/health")
def health():
    return {
        "service": "worker",
        "status": "healthy"
    }


@app.get("/process")
async def process(
    seconds: float = Query(default=1, ge=0, le=10)
):
    await asyncio.sleep(seconds)

    return {
        "status": "processed",
        "worker": socket.gethostname(),
        "pid": os.getpid(),
        "processing_time": seconds
    }