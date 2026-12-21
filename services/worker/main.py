import os
import socket
import asyncio
import logging
import asyncpg

from contextlib import asynccontextmanager
from fastapi import FastAPI, Query, HTTPException

import database

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await database.connect()
    yield
    await database.disconnect()


app = FastAPI(
    title="ResilienceLab Worker",
    lifespan=lifespan
)


@app.get("/health")
def health():
    return {
        "service": "worker",
        "status": "healthy"
    }


@app.get("/ready")
async def ready():
    try:
        await database.check_connection()

        return {
            "status": "ready",
            "database": "connected"
        }

    except (asyncpg.PostgresError, OSError, TimeoutError):
        logger.exception("Database readiness check failed")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


@app.get("/process")
async def process(
    seconds: float = Query(default=1, ge=0, le=10)
):
    await asyncio.sleep(seconds)

    try:
        record_id = await database.save_record(
            socket.gethostname(),
            seconds
        )

        return {
            "status": "processed",
            "worker": socket.gethostname(),
            "pid": os.getpid(),
            "processing_time": seconds,
            "record_id": record_id
        }

    except (asyncpg.PostgresError, OSError, TimeoutError):
        logger.exception("Failed to save processing record")

        raise HTTPException(
            status_code=503,
            detail="Unable to save processing record"
        )


@app.get("/records")
async def records():
    try:
        return await database.get_records()

    except (asyncpg.PostgresError, OSError, TimeoutError):
        logger.exception("Failed to retrieve records")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )