# Kubernetes Pods: Lifecycle, Configuration and Troubleshooting

## 1. Experiment Results

- Cluster: `resiliencelab`
- Context: `kind-resiliencelab`
- Container runtime: containerd
- Cluster provisioning tool: kind

### Architecture

```mermaid
flowchart TD
    Mac[MacBook] --> Docker[Docker Desktop Linux VM]
    Docker --> Node[Kind Node - Docker Container]
    Node --> Runtime[containerd]
    Runtime --> Pod[day7-storage Pod]
    Pod --> Writer[Writer Container]
    Pod --> Reader[Reader Container]
    Writer --> Volume[Shared emptyDir Volume]
    Reader --> Volume
```

## 2. Pod Identity and Lifecycle

A Pod is the smallest deployable and schedulable unit in Kubernetes. 
It logically groups one or more containers that run on the same node 
and share a network namespace.

A standalone Pod can contain multiple containers. The number of 
containers is independent of whether a Deployment manages the Pod.

A Deployment manages the desired number of Pod replicas through 
a ReplicaSet.

A standalone Pod is not automatically replaced when deleted, but 
its containers can restart according to its restart policy.

### Cluster, Namespace and Context

```text
Cluster: resiliencelab
├── Nodes (cluster-scoped)
└── Namespaces
    └── default
        ├── Standalone Pods
        │   └── Containers
        └── Deployment
            └── ReplicaSet
                └── Pods
                    └── Containers
```

- Nodes are cluster-scoped resources and do not belong to namespaces.
- Pods logically belong to namespaces but physically execute on nodes.
- A single node can run Pods belonging to different namespaces.
- Namespaces provide logical organization, not automatic network isolation.
- A context is a Kubernetes configuration concept, not a kind concept.
- A context references a cluster, user credentials and default namespace.
- Multiple contexts can reference the same cluster.
- Deleting a context does not delete the cluster.



### Environment Isolation

Different namespaces are suitable for environments that can safely
share infrastructure, such as development and testing.

Separate clusters are generally preferable for production isolation
because they reduce the blast radius of infrastructure failures.

Namespaces alone do not guarantee security or resource isolation.
Additional mechanisms include:

- RBAC
- NetworkPolicies
- ResourceQuotas
- Resource requests and limits

### Pod Phase vs. Container State

Pod phases:

- Pending
- Running
- Succeeded
- Failed
- Unknown

Container states:

- Waiting
- Running
- Terminated

CrashLoopBackOff is a container waiting reason, not a Pod phase.

A Pod can have a phase of Running while one of its containers is
repeatedly failing and restarting.

```bash
kubectl describe pod <pod-name>

kubectl get pod <pod-name> \
  -o jsonpath='{.status.containerStatuses}'
```

## 3. Shared Networking

Containers within the same Pod share:

- Linux network namespace
- IP address
- Network interfaces
- Loopback interface
- Port space
- Routing configuration

Containers within the same Pod can communicate using localhost.

Different Pods normally have separate Linux network namespaces,
even when they belong to the same Kubernetes namespace.

```mermaid
flowchart LR
    subgraph P1[Pod A - Network Namespace A]
        A[Container A :80]
        B[Container B :81]
        A <-->|localhost| B
    end

    subgraph P2[Pod B - Network Namespace B]
        C[NGINX :80]
    end

    A <-->|Pod IP through CNI Networking| C
```

### Pod-to-Pod Communication

By default, Kubernetes follows a flat networking model.

| Communication | Default Behavior |
|---|---|
| Containers within the same Pod | Allowed through localhost |
| Pods on the same node | Allowed |
| Pods on different nodes | Allowed |
| Pods in different namespaces | Allowed |
| Pods in different clusters | Not automatically configured |
| External client to Pod | Not automatically accessible |

The CNI networking implementation configures Pod networking,
including IP allocation and connectivity between Pods.

A Service is not required for direct Pod-to-Pod communication.
However, Services provide stable endpoints because Pod IP addresses
can change when Pods are replaced.

Network reachability does not guarantee application authorization
or that an application is listening on the requested port.

### Network Isolation

Unlike Docker bridge networks, Kubernetes namespaces do not
automatically isolate network traffic.

NetworkPolicies can restrict incoming and outgoing Pod traffic,
provided the networking implementation supports their enforcement.

Example default-deny policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: default
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

### Inspecting Pod Networking

```bash
kubectl get pods -o wide

kubectl exec <pod-name> -c <container-name> -- ip addr

kubectl exec <pod-name> -c <container-name> -- hostname -i
```

The `ip` and `hostname` utilities depend on what is installed
inside the container image.

`kubectl get pods -o wide` retrieves the Pod IP through the
Kubernetes API and does not depend on container utilities.

Actual Pod IP addresses and connectivity output: TODO.

## 4. Shared Storage and Container Restart vs. Pod Replacement

### Experiment 3 — Shared emptyDir Volume

The writer and reader containers mount the same underlying volume
at different mount paths.

- Writer mount path: `/shared`
- Reader mount path: `/logs`

Both mount paths point to the root of the same volume.

```mermaid
flowchart TD
    subgraph Pod
        W[Writer Container: /shared]
        R[Reader Container: /logs]
        V[Shared emptyDir Volume]
        W --> V
        R --> V
    end
```

### Volume Directory Structure

```text
Writer Container
/shared/
├── events.log
└── errors/
    └── error.log

Underlying Volume
/
├── events.log
└── errors/
    └── error.log

Reader Container
/logs/
├── events.log
└── errors/
    └── error.log
```

The volume does not contain the `/shared` or `/logs` directories.
These are mount points inside the respective containers.

Files are not copied or synchronized between the containers.
Both containers access the same underlying storage.

By default, a mountPath references the root of the volume.

A specific subdirectory can be mounted using `subPath`.

```yaml
volumeMounts:
  - name: shared-volume
    mountPath: /logs
    subPath: errors
```

### Container Restart Investigation

Attempted to terminate the writer container:

```bash
kubectl exec day7-storage -c writer -- kill -KILL 1
```

The container did not restart.

Observed Pod status:

```text
NAME           READY   STATUS    RESTARTS   AGE
day7-storage   2/2     Running   0          31m
```

Inspected the processes:

```bash
kubectl exec day7-storage -c writer -- ps
```

PID 1 was a shell running the writer's infinite loop.

Linux provides special signal protection to PID 1 within a
PID namespace. SIGKILL sent from within the same namespace
cannot terminate its namespace init process.

SIGTERM is also not guaranteed to work unless PID 1 handles
the signal appropriately.

### Alternative Container Termination Method

Identify the node:

```bash
kubectl get pod day7-storage -o wide
```

Identify the writer container through the node's container runtime:

```bash
docker exec <node-name> crictl ps --name writer
```

After verifying the correct container ID:

```bash
docker exec <node-name> crictl stop <container-id>
```

Observe the restart:

```bash
kubectl get pod day7-storage -w
```

Verify the shared volume:

```bash
kubectl exec day7-storage -c reader -- cat /logs/events.log
```

With restartPolicy Always, kubelet should restart the writer
container after it terminates.

The successful restart count and exact before/after output
remain to be recorded.

### Docker and CRI Architecture in kind

```mermaid
flowchart TD
    A[Docker CLI on MacBook] --> B[Docker Engine]
    B --> C[Kind Node Container]
    C --> D[containerd]
    E[crictl inside Node] --> D
    D --> F[Writer Container]
    D --> G[Reader Container]
```

In kind:

- Docker manages the containers that represent Kubernetes nodes.
- containerd inside each node manages Kubernetes workload containers.
- crictl interacts with the CRI-compatible container runtime.
- crictl ps lists running workload containers.
- crictl stop terminates a workload container through the runtime.

### Container Restart vs. Pod Replacement

| Property | Container Restart | Pod Replacement |
|---|---|---|
| Pod UID | Unchanged | New |
| Pod name | Unchanged | May change |
| Pod IP | Normally unchanged | May change |
| Container ID | New for restarted container | New |
| Restart count | Increases | Starts from zero |
| Container writable layer | Lost | Lost |
| emptyDir data | Retained | Lost |
| PersistentVolume data | Retained | Retained if same volume is reused |

During a container restart, the Pod remains intact. Its identity
remains unchanged, although its status and restart count change.

During Pod replacement, a new Pod and new containers are created.

The emptyDir volume is tied to the Pod lifecycle rather than
the individual container lifecycle.

Therefore, emptyDir data survives container restarts but does
not survive Pod deletion and recreation.

Files stored only in the container's writable layer do not
have this persistence guarantee.

## 5. Init Container Behavior

Regular init containers execute sequentially before application
containers start.

Each init container must complete successfully before the next
init container can start.

```mermaid
flowchart TD
    I1[Init Container 1] -->|Exit 0| I2[Init Container 2]
    I2 -->|Exit 0| I3[Init Container 3]
    I2 -->|Exit 1| Retry[Retry with Backoff]
    Retry --> I2
    I3 -->|Exit 0| App[Application Containers]
```

### Observations

- Init containers execute sequentially, not concurrently.
- Even without application-level dependencies, Kubernetes enforces
  their execution order.
- If the second init container fails, the third cannot start.
- Application containers remain blocked until initialization succeeds.
- If the second init container eventually succeeds, Kubernetes
  normally proceeds to the third without rerunning the first.
- Restarting an application container does not normally rerun
  completed init containers.
- Replacing the entire Pod causes initialization to execute again.

Init containers should be idempotent because Kubernetes may rerun
them under certain circumstances.

Idempotency means an operation can be executed repeatedly without
producing unintended additional effects.

## 6. ResilienceLab API Implementation

### Pod Manifest

```yaml
apiVersion: v1
kind: Pod

metadata:
  name: resiliencelab-api
  labels:
    app: resiliencelab-api

spec:
  restartPolicy: Always

  containers:
    - name: api
      image: resiliencelab-api:v5
      imagePullPolicy: Never
      ports:
        - containerPort: 8000
      env:
        - name: APP_ENV
          value: development
```

### Configuration Observations

- restartPolicy is configured at the Pod level.
- Always is the default Pod restart policy.
- ports is a list.
- env is a list of name/value pairs.
- containerPort does not configure the application's listening port.
- containerPort does not open or reserve a network port.
- containerPort provides metadata for Kubernetes and related tools.
- The API application listens on port 8000.
- imagePullPolicy Never requires the image to exist in the
  scheduled node's container runtime image store.

### Load Image into kind

```bash
kind load docker-image resiliencelab-api:v5 --name resiliencelab
```

### Validate Manifest

```bash
kubectl apply -f pod.yaml --dry-run=server
```

### Create Pod

```bash
kubectl apply -f pod.yaml
```

### Verify Pod

```bash
kubectl get pod resiliencelab-api -o wide
kubectl describe pod resiliencelab-api
```

### Verify Environment Variables

```bash
kubectl exec resiliencelab-api -c api -- printenv APP_ENV
```

Expected output:

```text
development
```

To inspect all environment variables:

```bash
kubectl exec resiliencelab-api -c api -- env
```

kubectl describe shows the configured environment variables,
whereas printenv verifies the actual environment inside the
running container.

### Verify API Health

```bash
kubectl port-forward pod/resiliencelab-api 8080:8000
```

From another terminal:

```bash
curl http://localhost:8080/health
```

Actual environment variable output and API health response: TODO.

## 7. Troubleshooting Incidents

### Incident 1 — Repeated Container Failure

#### Manifest

```yaml
apiVersion: v1
kind: Pod

metadata:
  name: day7-crash

spec:
  restartPolicy: Always

  containers:
    - name: application
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          echo "Application starting"
          sleep 2
          echo "Fatal configuration error"
          exit 1
```

#### Observations

- Actual Pod phase: Running
- Last termination reason: Error
- Exit code: 1
- Restart count: Increasing
- Component responsible for restart: kubelet

#### Root Cause

The container failure is intentionally simulated.

The shell executes `exit 1`, causing PID 1 to terminate with
an unsuccessful exit code.

The message "Fatal configuration error" is printed using echo.
There is no actual configuration error demonstrated by this script.

The issue is not with the BusyBox image or container resources.
The startup command intentionally terminates unsuccessfully.

#### Why Does the Restart Count Increase?

The kubelet restarts the failed container through the container
runtime according to restartPolicy Always.

Repeated restarts do not solve the root cause because the same
startup command executes and fails every time.

Kubernetes introduces backoff delays between repeated restarts,
resulting in CrashLoopBackOff.

#### Diagnostic Commands

```bash
kubectl describe pod day7-crash

kubectl logs day7-crash -c application

kubectl logs day7-crash -c application --previous
```

The --previous flag retrieves logs from the most recent terminated
container instance, not all previous restarts.

Its shorthand is `-p`.

#### Lessons Learned

- Exit code 0 indicates successful termination.
- Exit code 1 indicates unsuccessful termination.
- With restartPolicy Always, even exit code 0 triggers a restart.
- CrashLoopBackOff is not a Pod phase.
- A restart policy cannot fix persistent application errors.
- Logs and startup commands should be inspected before concluding
  that an image is faulty.

### Incident 2 — Port Conflict Inside a Pod

#### Prediction

Both NGINX containers would compete to bind to port 80.

The process that successfully binds to port 80 first would run,
while the other process would fail.

#### Observations

After deploying two NGINX containers inside the same Pod:

- One container successfully started.
- The second container failed because port 80 was already bound.

The order in which containers appear in YAML does not guarantee
which application binds to the port first.

#### Root Cause

Containers inside the same Pod share a Linux network namespace,
including the same IP address and port space.

Two NGINX processes cannot normally bind to the same IP address,
port and protocol simultaneously within that network namespace.

Expected error:

```text
bind() to 0.0.0.0:80 failed (98: Address in use)
```


#### Separate Pods vs. Same Pod

```mermaid
flowchart TD
    subgraph SeparatePods[Separate Pods]
        subgraph P1[Network Namespace A]
            A[NGINX :80]
        end
        subgraph P2[Network Namespace B]
            B[NGINX :80]
        end
    end

    subgraph SharedPod[Same Pod - Shared Network Namespace]
        C[NGINX :80]
        D[NGINX :80]
        C <-->|Port Conflict| D
    end
```

Separate Pods have separate Linux network namespaces.

Therefore, both NGINX processes can listen on port 80 without
conflicting with one another.

This is independent of whether the Pods belong to the same
Kubernetes namespace.

#### Diagnostic Commands

```bash
kubectl describe pod <pod-name>

kubectl logs <pod-name> -c <first-nginx>

kubectl logs <pod-name> -c <second-nginx> --previous
```

#### Can Port Forwarding Resolve the Conflict?

No.

```bash
kubectl port-forward pod/<pod-name> 8080:80
```

Port forwarding forwards traffic from the local machine to an
existing destination port inside the Pod.

It does not change the port on which an application listens.

The conflict occurs inside the Pod before port forwarding
takes place.

#### Resolution

Possible solutions:

1. Configure the second NGINX application to listen on port 81.
2. Run the NGINX containers in separate Pods.

Changing containerPort alone does not resolve the conflict.

If both containers declare containerPort 80 but their applications
actually listen on ports 80 and 81, there is no port conflict.

However, the manifest incorrectly documents the second application's
listening port, which could cause problems for resources relying
on that metadata.

#### Lessons Learned

- Kubernetes namespaces and Linux network namespaces are different.
- Containers within a Pod share the same port space.
- The application determines its actual listening port.
- containerPort describes the port rather than configuring it.
- Port forwarding cannot resolve an internal socket binding conflict.

### Incident 3 — Initialization Failure

#### Scenario

An init container was configured to terminate with exit code 1.

The NGINX application container had a valid image and configuration
but could not start.

#### Observations

- Pod phase: Pending
- Init container: Failing and retrying
- NGINX application container: Not started

Expected detailed status during backoff:

| Property | Expected Value |
|---|---|
| Pod condition Initialized | False |
| Init container state | Waiting |
| Init container waiting reason | CrashLoopBackOff |
| Init container last termination reason | Error |
| Init container exit code | 1 |
| NGINX container state | Waiting |
| NGINX container waiting reason | PodInitializing |

Exact condition and log output: TODO.

#### Root Cause

NGINX is waiting for the init container to complete successfully,
not merely for the init container to start.

Since the init container repeatedly terminates with exit code 1,
the Pod cannot complete initialization.

The Pod remains Pending because initialization has not completed.

#### Diagnostic Commands

```bash
kubectl describe pod <failed-init-pod>

kubectl logs <failed-init-pod> -c <init-container-name>

kubectl logs <failed-init-pod> -c <init-container-name> --previous
```

#### Resolution

Correct the failing initialization command or dependency.

Recreate the standalone Pod with the corrected manifest as needed.

#### Lessons Learned

- Regular init containers execute sequentially.
- Failure of an init container blocks subsequent init containers.
- Application containers cannot start until all regular init
  containers complete successfully.
- If a failed init container eventually succeeds, execution
  normally proceeds to the next init container.
- Application container restarts do not normally rerun init containers.
- Pod replacement causes initialization to execute again.



## 8. Lessons Learned 

### Kubernetes Architecture

- kind creates Kubernetes clusters using Docker containers as nodes.
- kubectl manages Kubernetes resources through the API server.
- A context is a saved connection profile.
- A context references a cluster; it does not contain the cluster.
- Nodes are cluster-scoped resources.
- Pods belong to namespaces and execute on nodes.
- Deployments manage Pods through ReplicaSets.

### Container Lifecycle

- A Pod and its containers have different identities and lifecycles.
- Kubelet handles individual container restarts.
- Controllers replace missing managed Pods.
- A standalone Pod is not automatically replaced after deletion.
- CrashLoopBackOff is a container waiting reason.
- Restart policies cannot resolve persistent application failures.

### Networking

- Containers inside a Pod share a Linux network namespace.
- Separate Pods normally have separate Linux network namespaces.
- Kubernetes namespaces do not automatically isolate network traffic.
- Pod-to-Pod communication is allowed by default.
- NetworkPolicies require a compatible networking implementation.
- containerPort is descriptive metadata.
- Port forwarding does not change application listening ports.

### Storage

- Containers can mount the same volume at different paths.
- Mount paths reference the root of the volume by default.
- subPath allows mounting a specific portion of a volume.
- emptyDir survives container restarts.
- emptyDir does not survive Pod replacement.
- Container writable layers do not provide persistent storage.

### Initialization

- Regular init containers run sequentially.
- Application startup depends on successful initialization.
- Init containers should be idempotent.
- Application container restarts do not normally rerun initialization.
