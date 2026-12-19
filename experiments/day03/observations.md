# Day 3 — Docker Networking and Service-to-Service Communication

## 1. Objective

Understand Docker networking, container communication, service discovery,
port publishing, dependency failures, and network troubleshooting.

## 2. Docker Networking

- Each container has its own network namespace, IP address, network
  interface, routing table, and loopback interface.
- Containers connected to the same bridge network can communicate
  with each other through virtual Ethernet (veth) pairs.
- The Docker bridge acts as a virtual network switch.
- On macOS, Docker networking operates inside Docker Desktop's Linux VM.

## 3. DNS and Service Discovery

Docker provides an embedded DNS resolver at `127.0.0.11` for
user-defined bridge networks.

Containers can communicate using container names instead of
hardcoded IP addresses.

Using service names is more reliable because container IP addresses
may change when containers are restarted or recreated. Docker DNS
resolves names to their current IP addresses.

However, successful DNS resolution does not guarantee that the
application is available.

## 4. DNS Resolver vs. Default Gateway

- DNS resolver translates names into IP addresses.
- Default gateway routes packets destined outside the local subnet.
- Containers within the same subnet communicate through the bridge
  without requiring the default gateway for routing.

## 5. Port Publishing

Port publishing maps a host port to a container port.

For example:

```bash
-p 9000:8001
```

- Host port: 9000
- Container port: 8001

Host-to-container communication uses the published host port.
Container-to-container communication on the same network uses the
container port.

## 6. Netfilter and Docker Networking

Docker uses Linux networking and firewall mechanisms to manage
traffic between the host and containers.

- DNAT: Translates the destination IP address and port to the
  container's IP address and port.
- Forwarding: Allows packets to travel between network interfaces.
- Connection tracking: Tracks connections and NAT mappings,
  enabling reverse translation of response packets.

## 7. Service-to-Service Communication

The API and worker are two independent services connected to the
same Docker network.

The API uses FastAPI to receive HTTP requests and HTTPX to send
HTTP requests to the worker.

Communication flow:

Client -> API -> Worker -> API -> Client

The API acts as both an HTTP server and an HTTP client.

### /worker-health

Checks whether the worker service is reachable and healthy.

### /process

Delegates a task to the worker and waits for the processing result.

## 8. Environment-Based Configuration

Instead of hardcoding the worker's address, the API uses an
environment variable:

```bash
WORKER_URL=http://worker:8001
```

This allows the worker's address to be changed without modifying
the application source code or rebuilding the image.

## 9. Failure Handling

Distributed services must handle dependency failures gracefully.

- HTTP 503: Service Unavailable.
- HTTP 504: Gateway Timeout.

Timeouts prevent the API from waiting indefinitely for an
unresponsive worker.

## 10. Troubleshooting Incidents

| Incident | Root Cause | Solution |
|----------|------------|----------|
| Connection refused | API uses its own localhost | Use worker:8001 |
| Incorrect port | API uses the published host port | Use container port 8001 |
| DNS resolution failure | Network mismatch, incorrect name, or default bridge | Inspect network and DNS |
| Unreachable application | Worker binds to 127.0.0.1 | Bind to 0.0.0.0 |

## 11. Network Diagnostics

A temporary Alpine container can be used to troubleshoot services
without installing unnecessary diagnostic tools in production
application containers.

```bash
docker run --rm -it \
  --network resiliencelab-net \
  alpine sh
```

Install diagnostic tools:

```bash
apk add --no-cache curl bind-tools iproute2
```

Diagnostic commands:

| Command | Purpose |
|---------|---------|
| ip addr | Inspect network interfaces |
| ip route | Inspect routing table |
| cat /etc/resolv.conf | Inspect DNS configuration |
| nslookup worker | Verify DNS resolution |
| ping -c 3 worker | Test network connectivity |
| curl http://worker:8001/health | Test worker availability |
| curl http://api:8000/health | Test API availability |
| curl http://api:8000/worker-health | Test service-to-service communication |

Using a temporary diagnostic container helps keep application
images lightweight and reduces their attack surface.

## 12. Key Takeaways

- Network isolation does not prevent controlled communication
  between containers.
- Localhost always refers to the current network namespace.
- Service names are preferable to hardcoded container IP addresses.
- Published host ports are not required for internal container
  communication.
- Applications must bind to an accessible network interface.
- DNS resolution, network connectivity, and application availability
  are separate aspects of troubleshooting.
- Services must handle dependency failures and timeouts gracefully.
- Temporary diagnostic containers help troubleshoot production
  applications without modifying their images.

## 13. Conclusion

Day 3 introduced the networking and communication fundamentals
required for distributed applications. These concepts establish
a foundation for Docker Compose, microservices, Kubernetes
Services, service discovery, and production troubleshooting.
