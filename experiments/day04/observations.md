# Day 4 — PostgreSQL, Persistent Storage and Database Resilience

## 1. Objective

Integrate PostgreSQL into ResilienceLab and understand persistent storage, asynchronous database access, connection pooling, backup and recovery, and database failure scenarios.

## 2. Architecture

```text
Client → API → Worker → PostgreSQL
```

The API communicates with the worker through HTTP. The worker performs processing and manages database interactions. The API can retrieve processing history without directly connecting to PostgreSQL. This demonstrates separation of concerns.

## 3. Docker Storage and Database Initialization

- A container's writable layer is removed when the container is removed.
- Named volumes have an independent lifecycle and can be reused by replacement containers.
- PostgreSQL stores its database files in its data directory, which must be backed by the correct persistent mount.
- On Docker Desktop for macOS, Docker-managed volumes reside inside the Linux VM.
- Bind mounts expose host files inside containers. Mounting an empty host directory over `/app` obscures existing image files without deleting them.
- An empty Docker volume normally receives existing files from its mount destination unless copying is disabled.
- The official PostgreSQL image initializes an empty data directory and runs scripts under `/docker-entrypoint-initdb.d/` during initial setup.
- Recreating a container with its existing initialized volume does not reinitialize the database.
- A fresh deployment by another developer initializes its own database; historical records are not transferred by cloning the repository.

## 4. Experiment 1 — Container Recreation and Persistence

| Observation | Result |
|---|---|
| Historical records survived container removal and recreation | Yes |
| Worker recovered database connectivity automatically | Yes |
| Worker required a restart | No |
| PostgreSQL skipped initialization | Expected from retained records; log confirmation not supplied |

The experiment demonstrates persistence across container recreation and recovery from temporary dependency unavailability. It does not prove that every request succeeds during an outage.

Verification commands:

```bash
docker inspect db --format '{{json .Mounts}}'
docker volume ls
docker logs db
```

The message `PostgreSQL Database directory appears to contain a database; Skipping initialization` confirms reuse of an initialized data directory.

## 5. Asynchronous Database Access and Connection Pooling

The worker uses `asyncpg` to communicate asynchronously with PostgreSQL. A connection pool avoids establishing a new database connection for every request.

| Configuration | Purpose |
|---|---|
| `min_size=1` | Initial pool size |
| `max_size=5` | Maximum pooled connections per worker process |
| `timeout=3` | Connection establishment timeout |
| `command_timeout=3` | Default database command timeout |
| `pool.acquire(timeout=2)` | Time allowed to acquire a connection |

`async with pool.acquire()` borrows a connection and automatically releases it when the block exits. `fetchval()` returns a single value, such as the ID from `INSERT ... RETURNING id`. Parameterized SQL queries help prevent SQL injection.

Asynchronous I/O allows the event loop to handle other requests while waiting for database or network operations. It does not mean the client receives an immediate response: our HTTP request-response pattern still waits for processing to complete.

## 6. Experiment — Concurrent Requests

```bash
for i in {1..10}; do
  curl -s 'http://localhost:8080/process?seconds=1' &
done
wait
```

```bash
docker exec db psql -U resilience -d resiliencelab -c "SELECT pid, usename, state, client_addr FROM pg_stat_activity WHERE datname = 'resiliencelab';"
```

| Observation | Result |
|---|---|
| Concurrent requests submitted | 10 |
| Successful responses | 10 |
| Record IDs | 19–28 |
| Pooled connections after completion | 5 idle connections |
| Diagnostic connection | 1 active local socket connection |
| Pool maximum respected | Yes, in the observed snapshot |

The pool reused connections across requests and retained idle connections for subsequent operations. The output does not establish how long requests waited for a connection or the exact peak query concurrency.

## 7. Timeouts and Idempotency

An API timeout does not necessarily cancel worker processing. A worker may complete a task and commit its result even after the client receives a timeout.

Retries can therefore produce duplicate records unless the operation is idempotent. An idempotency key can identify retries of the same logical operation; a database uniqueness constraint and atomic handling can prevent duplicate effects.

For long-running tasks, an alternative design is to return HTTP 202 with a task ID and allow clients to retrieve the result later. This is asynchronous task processing, distinct from asynchronous I/O.

## 8. Backup and Recovery

Create a logical backup on the Mac:

```bash
docker exec db pg_dump -U resilience resiliencelab > backup.sql
```

`pg_dump` runs inside the container, while the host shell redirects its output to a file on the Mac.

Create a separate recovery database within the same PostgreSQL server:

```bash
docker exec db createdb -U resilience resiliencelab_recovery
```

Restore a plain SQL backup into a fresh recovery database:

```bash
docker exec -i db psql -U resilience -d resiliencelab_recovery -v ON_ERROR_STOP=1 < backup.sql
```

Verify the restored records and compare them with the backup's expected contents. A successful restoration was not explicitly confirmed in the supplied experiment results.

Persistence is not a substitute for backups. Backups should be stored independently of the primary volume, preferably off-site, and restoration should be tested regularly.

## 9. Incident Analysis

### Incident 1 — Historical Records Missing After Container Recreation

**Root cause:** The original volume may not have been mounted, a different volume may have been attached, or the mount destination may be incorrect.

**Diagnosis:** Inspect mounts, list volumes, review PostgreSQL initialization logs and query the records.

**Recovery:** Stop the incorrectly configured container and recreate it with the original volume and correct destination. Verify the records. Do not delete volumes during troubleshooting. If the original data is lost, restore from a valid backup.

### Incident 2 — Password Change Does Not Take Effect

**Root cause:** Changing `POSTGRES_PASSWORD` in `.env` does not change the password of an existing PostgreSQL role.

**Diagnosis:** Review worker logs for authentication failures and verify the configured role.

**Recovery:** Connect as an authorized database role, change the password using `\password resilience`, update the application secret, and recreate the worker with the new environment variables.

**Prevention:** Use a secrets manager, coordinate credential rotation, and avoid using database superuser credentials for applications. A regular role can change its own password; Linux root does not automatically have PostgreSQL privileges.

### Incident 3 — Database Connection Exhaustion

**Scenario:** 20 worker replicas with a maximum pool size of 10 can demand 200 connections, exceeding PostgreSQL's assumed limit of 100.

**Diagnosis:** Check `docker stats`, worker logs, `SHOW max_connections;`, and connection counts in `pg_stat_activity`. CPU and memory can remain low even when connection slots are exhausted. `df -h` measures disk usage, not RAM.

**Recovery:** Reduce the pool size to 4 per replica, assuming a connection budget of 80 and a reserve of 20. Recreate workers gradually, ensuring sufficient connection headroom during replacement. Existing pools do not automatically resize when configuration changes. Graceful shutdown allows borrowed connections to be returned before closing the pool.

**Alternative:** Increase `max_connections` after evaluating memory requirements and load testing. This requires a PostgreSQL restart and affects availability in a single-instance deployment.

**Long-term prevention:** Use PgBouncer where appropriate, monitor pool utilization and wait times, implement backpressure, and budget connections across replicas and other services. Shorter timeouts fail faster; longer timeouts allow more waiting but do not remove the bottleneck.

### Incident 4 — Missing Table After Updating init.sql

**Root cause:** Initialization scripts are not rerun when PostgreSQL starts with an existing initialized data directory.

**Diagnosis:** Review database logs and list tables with `\dt`.

**Recovery:** Apply a versioned database migration to create the missing table without reinitializing the database.

**Prevention:** Track migrations using tools such as Alembic or Flyway. Test migrations and take backups before production changes. Schema changes may acquire locks, so migrations do not automatically guarantee zero downtime.

### Incident 5 — Database and Backup Loss

**Root cause:** Storing the only backup in the primary volume creates a single point of failure.

**Recovery:** Search for independent backups, snapshots or other recoverable copies. If none exist, there is no reliable recovery method.

**Prevention:** Automate backups, store them independently and off-site, configure retention, and test restoration. Follow the 3-2-1 backup principle: three copies, two storage media, one off-site copy.

## 10. Security Observations

The worker currently uses `POSTGRES_USER`. If the database was initialized with `POSTGRES_USER=resilience` and privileges have not been modified, the worker connects as a superuser. This violates the principle of least privilege.

A production worker should use a dedicated restricted role with only the required permissions, such as SELECT and INSERT on processing records and any required sequence privileges. Schema migrations and administrative operations should use separate authorized roles.

## 11. Key Takeaways

- Containers are disposable; persistent data must have an independent lifecycle.
- Initialization creates a fresh database; migrations evolve an existing database.
- Connection pooling improves efficiency but must be sized across all application replicas.
- Scaling application replicas can overwhelm downstream dependencies.
- A timeout does not prove an operation failed.
- Idempotency makes retries safer.
- Persistence, backup, recovery and high availability address different failure scenarios.
- Production changes must consider security, data integrity and availability.

## 12. Conclusion

Day 4 extended ResilienceLab with persistent PostgreSQL storage and asynchronous database access. Container recreation preserved historical records, the worker recovered connectivity, and ten concurrent requests completed successfully using a pool of five observed connections. The incident exercises highlighted the importance of independent backups, controlled schema changes, connection budgeting, credential management and graceful recovery.
