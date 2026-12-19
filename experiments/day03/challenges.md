**Why can `net-a` resolve `net-b` without knowing its IP address beforehand?**

Since `net-a` and `net-b` are connected to the same user-defined Docker network, they can resolve each other's names using Docker's embedded DNS server. The DNS server maps container names to their respective IP addresses, eliminating the need to know their IP addresses beforehand.

**What is the difference between the DNS resolver address and the default gateway?**

- **DNS resolver:** Resolves container names and domain names into IP addresses. Docker's embedded DNS resolver typically uses `127.0.0.11`.
- **Default gateway:** Routes packets destined for addresses outside the container's local subnet.

Containers within the same subnet communicate through the Docker bridge without requiring the default gateway for routing.

**Why is using service names more reliable than hardcoding container IP addresses?**

Using service names is more reliable because container IP addresses may change when containers are restarted or recreated. Docker's embedded DNS dynamically resolves service names to their current IP addresses, eliminating the need to update hardcoded IP addresses.

Service names also support scalability and DNS-based load balancing when multiple container replicas are associated with the same service name.

### Incident 1 — Connection refused

Each Docker container has its own network namespace and loopback interface. When the API uses `localhost:8001`, it attempts to connect to itself rather than the worker container.

Since both containers are connected to the same user-defined Docker network, the API can communicate with the worker using its container name, which is resolved through Docker's embedded DNS.

**Fix:**

```bash
WORKER_URL=http://worker:8001
```

### Incident 2 — Incorrect port

Port 9000 is the published host port, whereas port 8001 is the container port.

When containers communicate within the same Docker network, they use container ports rather than published host ports.

**Fix:**

```bash
WORKER_URL=http://worker:8001
```

- Host-to-container communication: `localhost:9000`
- Container-to-container communication: `worker:8001`

### Incident 3 — DNS resolution failure

Possible causes:

1. The containers are connected to different Docker networks.
2. The worker container name is incorrect or the required network alias is missing.
3. The containers are connected to the default bridge network, which does not provide automatic container-name resolution like user-defined bridge networks.

**Investigation:**

Inspect the network and verify connected containers:

```bash
docker network inspect resiliencelab-net
```

Inspect container names, network configurations, and aliases:

```bash
docker inspect api
docker inspect worker
```

Test DNS resolution from inside the API container:

```bash
docker exec api python -c "import socket; print(socket.gethostbyname('worker'))"
```

### Incident 4 — Unreachable application

When Uvicorn is configured with `--host 127.0.0.1`, the application listens only on the worker container's loopback interface. Therefore, it is accessible from within the worker container but not from other containers, even when they share the same Docker network.

**Fix:**

```bash
uvicorn main:app --host 0.0.0.0 --port 8001
```

Binding to `0.0.0.0` allows the application to listen on all IPv4 network interfaces within the container, making it accessible to other containers on the same network.