# Day 1 — Containerization Fundamentals

## Environment

- Host OS: macOS
- Processor: Apple Silicon
- RAM: 16 GB
- Docker version: 28.0.1
- Container image architecture: linux/arm64

## Experiment 1 — Process Isolation

**Observation:** Processes running inside separate containers are isolated from one another. Each container has its own view of running processes and process IDs, even though the containers share the same underlying Linux kernel.

Command used:

`docker exec <container_id> ps`

PID namespaces are the kernel mechanism that enables process isolation.

## Experiment 2 — Network and Hostname Isolation

**Observation:** Multiple containers can use the same logical port without conflict because they have separate network namespaces.

Experimented by running two containers using port 80 internally and mapping them to different host ports. Both containers were accessible independently.

Two containers cannot publish the same host port on the same host IP address using the same transport protocol. However, the same port number can be used when the host IP addresses or transport protocols are different.

Network namespaces enable network isolation, while UTS namespaces enable hostname isolation.

## Experiment 3 — Filesystem Isolation

**Observation:** Files created inside one container are not accessible from another container by default.

Mount namespaces and separate container filesystems enable filesystem isolation. However, files can be shared intentionally using volumes or bind mounts.

## Experiment 4 — Container Lifecycle

**Observation:** A container can be created, started, stopped, restarted and removed.

Typical workflow:

Pull image → Run container → Stop container → Start container again (optional) → Remove container

Stopping a container does not remove its filesystem, configuration or name.

## Experiment 5 — Resource Limits

- Configured memory limit: 256 MiB
- Configured CPU limit: 0.5 CPU

**Observation:** Resource limits define the maximum resources a container is allowed to consume, not the resources it must consume.

Cgroups are the Linux kernel mechanism responsible for enforcing resource limits.

CPU usage and configured CPU limits can be observed using:

`docker stats`

`docker exec lab-nginx cat /sys/fs/cgroup/cpu.max`

Exceeding the CPU quota results in throttling, while exceeding the memory limit may result in OOM killing if memory cannot be reclaimed.

## Experiment 6 — Image Architecture

**Observation:** ARM64 and AMD64 are different CPU architectures. Binaries compiled for one architecture cannot execute natively on the other.

Container images must contain binaries compatible with the underlying processor architecture for native execution. However, cross-architecture execution is possible through emulation.

Multi-platform container images allow the appropriate image variant to be selected based on the host architecture.

## Key Takeaways

- Containers share an underlying kernel.
- Docker Desktop on macOS uses a Linux virtual machine to run Linux containers.
- Namespaces provide isolation.
- Cgroups provide resource management and restrictions.
- Network ports are logical identifiers rather than physical resources.
- Container resource limits are maximum allowances, not guaranteed reservations.
- Container images are dependent on CPU architecture for native execution.
