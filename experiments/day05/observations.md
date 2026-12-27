# Day 5 — Docker Compose and Service Resilience

## Objectives

Migrate ResilienceLab from manually managed containers to Docker Compose, preserve existing database data, segment networks, configure health checks and startup dependencies, and investigate failure recovery and horizontal scaling.

## 1. Compose and desired configuration

Docker Compose describes the desired configuration of a multi-container application. `docker compose up -d` reconciles services with that configuration, creating or recreating containers when necessary. `docker compose restart` only restarts existing containers and does not apply changed environment variables or service configuration.

- Declare services, networks, volumes and persistent replica counts in the Compose configuration for reproducibility.
- A previous CLI scaling override is not a durable declaration of the desired replica count; a subsequent `up` can reconcile replicas back to the configured count. Specify all required `--scale` overrides or declare `scale` in the file.
- Containers belonging to services removed from the file are not necessarily deleted automatically: `--remove-orphans` explicitly removes orphaned project containers. Unrelated manually created containers are not managed by Compose.
- `docker compose up -d --build` builds custom images, tags them using the `image` field, and starts services. A separate manual build is unnecessary.
- `docker compose config --quiet` validates the configuration before deployment.

## 2. ResilienceLab architecture

![img.png](img.png)

The worker has an interface on each network; the API and database each have an interface on only their respective network.

The worker belongs to both networks. The API and database do not share a network, so direct communication is blocked under normal Docker bridge isolation. The worker is an application-level intermediary, not a router. Only the API publishes a host port; the worker and database use internal service discovery.

| Communication | Expected result |
|---|---|
| API → Worker | Allowed |
| Worker → DB | Allowed |
| API → DB | Blocked |
| DB → API | Blocked |

The API uses `http://worker:8001`; the worker uses `db:5432`. Docker DNS resolves service names on shared networks.

## 3. Environment configuration and image builds

Root `.env` supplies Compose interpolation variables such as `HOST_IP=127.0.0.1` and `API_PORT=8080` for `${HOST_IP}:${API_PORT}:8000`. The API-specific `services/api/.env` supplies `WORKER_URL=http://worker:8001` through `env_file`. Service `env_file` injects runtime variables; it does not supply Compose interpolation variables. Explicit `environment` values override `env_file` values.

Environment files are not automatically built into images. However, `COPY . .` can accidentally copy them from the build context. Exclude `.env` and `.env.*` using `.dockerignore`, and exclude secrets from Git. Runtime environment changes require container recreation, not an image rebuild. Limit database credentials to services that need them.

## 4. Health checks and startup ordering

- API: `http://127.0.0.1:8000/health`.
- Worker: `http://127.0.0.1:8001/ready` (database-dependent readiness).
- DB: `pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"` using `CMD-SHELL` in Compose. Double dollar signs defer variable expansion to the container shell.

Health checks run inside their respective containers, so they use internal ports rather than published host ports. `CMD` executes directly; `CMD-SHELL` uses a shell; `NONE` disables a health check. The correct spelling is `CMD-SHELL`, not `CMD_SHELL`.

`interval: 5s`, `timeout: 3s`, `retries: 5`, and `start_period: 10s` configure check frequency, timeout, consecutive counted failures and startup grace period. Health-check retries detect health; they do not retry application connections.

`depends_on: condition: service_healthy` gates startup (DB → worker → API), not ongoing dependency health. `pg_isready` checks whether PostgreSQL accepts connections, not whether credentials, schema or application queries are valid. A TCP check using `-h 127.0.0.1` can avoid reporting readiness against the temporary Unix-socket-only server used during fresh initialization.

## 5. Experiments and observations

### Configuration reconciliation

Restarting a service retains its container configuration. Running `up` applies changed configuration by recreating affected containers when necessary. Inspect container IDs before and after to distinguish restart from recreation.

### Network isolation

The application network contains API and worker; the data network contains worker and DB. This reduces unnecessary database exposure. Service discovery is scoped to shared networks.

### Dependency failure

When the DB is manually stopped, `restart: unless-stopped` respects the stop. The worker can remain running while becoming unhealthy if its readiness endpoint checks database access. Compose does not stop the API merely because the worker becomes unhealthy. The API's independent `/health` can still return 200 while worker-dependent requests fail.

### Process termination and restart policy

A container's running state and health status are separate. Docker restart policies respond to process exit, not unhealthy status. PID 1 is the main process in the container's PID namespace (Uvicorn in the exec-form worker configuration). Sending SIGKILL to PID 1 from inside its own PID namespace may not terminate it because of Linux signal protections. An explicit Docker kill is not a reliable simulation of automatic crash recovery because manual stopping can suppress restart behavior.

For a worker whose PID 1 handles SIGTERM, an internal termination can test exit-based recovery:

```bash
docker compose exec worker python -c 'import os, signal; os.kill(1, signal.SIGTERM)'
docker inspect "$(docker compose ps -aq worker)" --format 'RestartCount={{.RestartCount}} StartedAt={{.State.StartedAt}}'
```

A successful health response after a failure does not prove that no restart occurred. Inspect restart count and start time. Automatic recovery from the internal SIGTERM test was not confirmed in the recorded discussion.

### Resource lifecycle and data persistence

The reported down/up experiment preserved the historical records, external network and persistent volume. Compose-managed data network was recreated.

| Resource | `docker compose down` | Subsequent `up` |
|---|---|---|
| API, worker, DB containers | Removed | Recreated |
| `resiliencelab_data-network` | Removed | Recreated |
| External `resiliencelab-net` | Preserved | Reused |
| External `resiliencelab-db-data` | Preserved | Reattached |
| Docker images | Preserved by default | Reused or rebuilt |
| Historical database records | Preserved | Accessible again |

**Compose will not delete an external volume through `docker compose down -v`.** A normal Compose-managed named volume also persists through ordinary `down`, but `down -v` removes it. Never run two PostgreSQL instances against the same data directory simultaneously.

## 6. Incident analysis

### Incident 1 — Stale configuration

`docker compose restart api` does not reload changed Compose or environment configuration. Apply changes with `docker compose up -d api`, or explicitly recreate only the API with `docker compose up -d --no-deps --force-recreate api`. Verify with `docker compose exec api printenv WORKER_URL`.

### Incident 2 — Startup race condition

A running container does not necessarily mean its application is ready. On slower systems, the worker may attempt a connection before PostgreSQL accepts connections.

Infrastructure solution: DB health check plus `depends_on: service_healthy`.

Application solution: bounded connection retries with exponential backoff and jitter. Backoff reduces retry frequency; jitter spreads retry attempts across replicas to avoid the thundering herd problem. Runtime reconnection is necessary because startup ordering does not guarantee continued availability. The discussed worker has pooling and timeouts, but explicit backoff and jitter have not been confirmed as implemented.

### Incident 3 — Unhealthy but running

An unhealthy worker can continue running with restart count zero even under `restart: always`. Restarting it repeatedly during a DB outage will not repair the database and may increase load.

Alert on sustained failure, investigate logs, database health, DNS, connectivity and credentials, allow bounded reconnection attempts, and verify recovery. Restart selectively if the worker itself cannot recover. Readiness failures indicate inability to serve requests; liveness failures indicate the process may need restarting. Compose does not automatically restart unhealthy containers or remove them from DNS-based traffic.

### Incident 4 — Broken horizontal scaling

A fixed `container_name: worker` prevents scaling because container names must be unique on a Docker Engine. Remove it and use `docker compose up -d --scale worker=4`. Compose generates unique names, and other services continue using `worker:8001`. DNS can return replica addresses but does not guarantee equal or health-aware load balancing.

**Container ports are isolated by network namespaces. Published host ports are shared host resources and cannot conflict on the same host IP and protocol.** Thus, replicas can all listen on internal port 8001, but cannot all publish the same host binding. Keep workers internal, use dynamically assigned host ports, or introduce a reverse proxy if external access is required.

Connection budgeting: 25 workers × pool maximum 5 = 125 potential connections, exceeding a hypothetical DB limit of 100. Reducing each pool to 3 limits worker connections to 75, leaving 25 slots for other clients and reserved capacity. Idle pooled connections also count. With 10 concurrent requests and three occupied connections, seven wait asynchronously for a connection; acquisition may time out rather than retry automatically. Investigate slow queries, indexes, long transactions, leaks and resource saturation before increasing pool sizes. Horizontal scaling must respect the connection budget; backpressure limits pending requests and can reject excess traffic with 503.

### Incident 5 — Unexpected empty database

Changing the external volume declaration to a default Compose-managed volume can create `resiliencelab_app-volume` instead of reusing `resiliencelab-db-data`. PostgreSQL initializes the new empty data directory. Both types of named volumes are persistent; the issue is different storage, not lack of persistence.

Volume names are unique within a Docker Engine. The same name on another laptop identifies separate storage. Git cloning does not transfer Docker volume contents. The official PostgreSQL entrypoint checks for `PG_VERSION` in `$PGDATA`, not the volume name, to decide whether initialization is needed.

Reproducible onboarding: document prerequisites, create required external resources if using them, version initialization scripts and migrations, supply seed data, and automate restoration of a sanitized backup when historical data is required. A Compose-managed volume is suitable for fresh local development.

## 7. PostgreSQL initialization and inspection

For the PostgreSQL 17 image, mount persistent data at `/var/lib/postgresql/data` and the initialization script at `/docker-entrypoint-initdb.d/init.sql:ro`. The initialization directory is an official-image convention. Scripts run on fresh initialization, not every startup. Initialization establishes schema, constraints, indexes, roles or seed data as needed; migrations change an existing database; backups restore previously saved data.

```bash
docker compose exec db psql -U resilience -d postgres -l
docker compose exec db psql -U resilience -d resiliencelab -c 'SHOW data_directory;'
```

Inside `psql`, `\l` lists databases, `\du` lists roles, `\dt` lists tables, and `\q` exits. Without explicit options, `psql` defaults to the OS username and a database matching the selected username, which explains the observed missing root role and missing resilience database errors.

## 8. Key takeaways

- Desired configuration and runtime state are different; recreation applies configuration changes.
- Network segmentation limits direct access, while service DNS enables discovery.
- Health monitoring, startup ordering, restart policies and application recovery solve different problems.
- Horizontal scaling requires unique container names, compatible port bindings and a database connection budget.
- Container, network, image and data lifecycles are independent.
- Reproducible infrastructure does not automatically reproduce historical data.

