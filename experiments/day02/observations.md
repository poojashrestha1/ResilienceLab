# Day 2 — Docker Image Engineering

## Experiment 1 — Build Caching

- Initial build time: 8.9s
- Cached rebuild time: 0.7s
- Build time reduction: 92.13%

**Steps reused from cache:**

```dockerfile
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
```

**Step invalidated after modifying main.py:**

```dockerfile
COPY main.py .
```

**Explanation:** Docker reuses unchanged build layers. Installing dependencies before copying application code avoids unnecessary dependency installation when the source code changes.

## Experiment 2 — Image Inspection

- Image: resiliencelab-api:v1
- Architecture: ARM64
- Image content size: 57.52 MB
- Local storage footprint: 250 MB
- Filesystem layers: 8

**Startup command:**

```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Image inspection provides information about image architecture, configuration, filesystem layers and startup commands.

## Experiment 3 — Runtime Configuration

**Development container:**

```json
{"hostname":"51e60f88b4f4","pid":1,"architecture":"aarch64","environment":"development"}
```

**Production container:**

```json
{"hostname":"2be184666c00","pid":1,"architecture":"aarch64","environment":"production"}
```

**Explanation:** A single image can create multiple isolated containers with different runtime configurations. Environment variables allow application behavior to change without rebuilding the image.

## Experiment 4 — Graceful Termination

**Main process:** Uvicorn (PID 1)

**Command:**

```bash
docker stop <container_name>
```

**Shutdown logs:**

```text
INFO: Shutting down
INFO: Waiting for application shutdown.
INFO: Application shutdown complete.
INFO: Finished server process [1]
```

**Explanation:** Docker sends SIGTERM to the main process by default. Using the exec form of CMD allows Uvicorn to receive the signal directly and shut down gracefully.

## Experiment 5 — Image Optimization

| Approach | Content size | Local storage |
|---|---:|---:|
| Single-stage | 57.52 MB | 250 MB |
| Multi-stage (Wheels) | 52.04 MB | 238 MB |
| Multi-stage (Venv) | 52.59 MB | 242 MB |

| Approach | Content reduction | Local size reduction |
|---|---:|---:|
| Wheels | 9.53% | 4.80% |
| Venv | 8.58% | 3.20% |

**Runtime user:** appuser

**Runtime group:** appgroup

**Optimization techniques:**

- Multi-stage builds
- Python wheels and virtual environments
- Temporary BuildKit bind mounts
- Disabling pip caches
- Non-root execution

**Explanation:** The wheel-based approach produced the smallest image. Multi-stage builds separate build-time dependencies and artifacts from the runtime environment. Non-root execution improves container security.

## Experiment 6 — Architecture Compatibility

- Host architecture: ARM64
- Native image architecture: ARM64
- Cross-platform image architecture: AMD64

The AMD64 image was built using Docker Buildx and successfully started on the ARM64 host.

**Explanation:** Container images must be compatible with the target processor architecture or use a supported emulation or translation mechanism.

## Experiment 7 — Image Size and Storage Footprint

An inconsistency was observed between the sizes reported by:

```bash
docker image inspect
docker images
docker system df -v
```

The AMD64 image was inspected before and after starting a container.

| Metric | Before | After |
|---|---:|---:|
| Local storage | 57.5 MB | 225.2 MB |
| Containers | 0 | 1 |
| Image ID | 0e7232521056 | 0e7232521056 |

**Additional storage:** 167.7 MB

**Explanation:** The unchanged image ID demonstrates that the image was not rebuilt or modified. The increased storage footprint supports the explanation that Docker retains compressed image content and unpacks filesystem layers for execution.

### Shared and Unique Storage

| Image | Shared size | Unique size |
|---|---:|---:|
| v1 | 192.2 MB | 57.52 MB |
| venv | 159.2 MB | 82.93 MB |
| wheels | 159.2 MB | 78.6 MB |
| amd64 | 0 B | 225.2 MB |

Docker shares identical layers across images, reducing redundant storage consumption. Each container also maintains its own writable filesystem layer.



