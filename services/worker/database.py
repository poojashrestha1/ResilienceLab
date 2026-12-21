import os
import asyncpg

pool = None


async def connect():
    global pool

    pool = await asyncpg.create_pool(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        database=os.environ["POSTGRES_DB"],
        min_size=1,
        max_size=5,
        timeout=3,
        command_timeout=3
    )


async def disconnect():
    global pool

    if pool is not None:
        await pool.close()
        pool = None


async def save_record(hostname, seconds):
    async with pool.acquire(timeout=2) as conn:
        return await conn.fetchval(
            """
            INSERT INTO processing_records
                (worker_hostname, processing_time, status)
            VALUES ($1, $2, $3)
            RETURNING id
            """,
            hostname,
            seconds,
            "processed"
        )


async def get_records():
    async with pool.acquire(timeout=2) as conn:
        rows = await conn.fetch(
            """
            SELECT *
            FROM processing_records
            ORDER BY id DESC
            LIMIT 100
            """
        )

        return [dict(row) for row in rows]


async def check_connection():
    async with pool.acquire(timeout=2) as conn:
        return await conn.fetchval("SELECT 1")