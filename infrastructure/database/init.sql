CREATE TABLE IF NOT EXISTS processing_records (
    id BIGSERIAL PRIMARY KEY,
    worker_hostname TEXT NOT NULL,
    processing_time DOUBLE PRECISION NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);