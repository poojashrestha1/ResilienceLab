# Day 6 — Kubernetes Fundamentals and Cluster Architecture





## Kubernetes Architecture

```mermaid
flowchart TD
    User[kubectl] --> API[API Server]

    subgraph CP[Control Plane]
        API <--> ETCD[etcd]
        CM[Controller Manager] <--> API
        SCH[Scheduler] <--> API
    end

    subgraph WN[Worker Node]
        KL[Kubelet]
        CR[Container Runtime]
        POD[Application Pod]

        KL --> CR
        CR --> POD
    end

    API <--> KL
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| API Server | Central interface for Kubernetes resource operations |
| etcd | Persistent storage of Kubernetes cluster state |
| Scheduler | Selects suitable nodes for unscheduled Pods |
| Controller Manager | Runs controllers that reconcile actual and desired state |
| Kubelet | Manages Pod and container lifecycles on a node |
| Container Runtime | Creates, starts and stops containers |
| CNI Plugin | Configures Pod networking |

The scheduler and controllers communicate through the API server rather than directly accessing etcd.

The kubelet communicates with the container runtime through the Container Runtime Interface (CRI).

---

## Declarative Configuration and Reconciliation

Kubernetes follows a declarative management model.

Users specify the desired state, and Kubernetes controllers continuously attempt to reconcile the actual state with that desired state.

For example:

```yaml
spec:
  replicas: 3
```

This configuration declares that three Pod replicas should exist.

If one Pod is deleted, the ReplicaSet controller detects the difference between the actual and desired replica count and requests a replacement.

### Imperative vs Declarative

Imperative configuration specifies an action to perform.

Declarative configuration specifies the desired outcome.

```bash
# Imperative
kubectl create deployment nginx --image=nginx

# Declarative
kubectl apply -f deployment.yaml
```

---

## Deployment-Managed Pod Deletion

### Observations

| Question | Observation |
|---|---|
| Does Kubernetes create a replacement Pod? | Yes |
| Does the replacement have the same name? | No |
| Does it have the same IP address? | Usually no; IP reuse is possible |
| Which component initiated the replacement? | ReplicaSet controller |
| Which component selected its node? | Scheduler |
| Which component arranged container startup? | Kubelet |
| Which component actually starts the containers? | Container runtime |

### Internal Workflow

1. ReplicaSet controller detects a replica shortage.
2. ReplicaSet controller requests a new Pod through the API server.
3. The API server persists the Pod object in etcd.
4. The scheduler selects a suitable node.
5. The scheduler records the node assignment through the API server.
6. The kubelet detects the assigned Pod.
7. The container runtime prepares the Pod sandbox and containers.
8. Pod networking is configured through the CNI plugin during sandbox setup.
9. Application containers start.

This demonstrates Kubernetes self-healing through reconciliation.

---

## Standalone Pod vs Deployment-Managed Pod

Deleting a standalone Pod does not produce a replacement because no workload controller maintains its existence.

Deleting a Deployment-managed Pod creates a mismatch between the desired and actual replica count.

The ReplicaSet controller creates a replacement Pod to resolve that mismatch.

| Behavior | Standalone Pod | Deployment-managed Pod |
|---|---|---|
| Container crash recovery | Depends on restart policy | Yes |
| Pod deletion recovery | No | Yes |
| Desired replica count maintained | No | Yes |
| Workload controller | None | ReplicaSet |

---

## Container Restart vs Pod Replacement

Kubernetes does not necessarily create a new Pod when a container crashes.

The kubelet can restart the container within the existing Pod.

### Restart Policies

| Policy | Behavior |
|---|---|
| Always | Restarts containers whenever they exit |
| OnFailure | Restarts containers after unsuccessful exits |
| Never | Does not restart containers |

Deployment-managed Pods must use `restartPolicy: Always`.

### Identity Comparison

| Attribute | Container Restart | Pod Replacement |
|---|---|---|
| Pod name | Unchanged | Usually changes |
| Pod UID | Unchanged | Changes |
| Pod IP | Normally unchanged | May change |
| Container ID | Changes | Changes |
| Responsible component | Kubelet | Workload controller |

Container recovery and Pod recovery are separate mechanisms.

---

##  Node Failure and Pod Recovery

When a worker node fails:

1. The node stops sending heartbeats.
2. The node controller detects the missing heartbeats.
3. The node readiness condition becomes Unknown.
4. Unreachable-node taints are applied.
5. Affected Pods are evicted after their applicable toleration period.
6. The ReplicaSet controller detects missing replicas.
7. Replacement Pods are created.
8. The scheduler assigns them to healthy nodes.

Kubernetes does not immediately replace Pods after a missed heartbeat because the failure might be temporary.

Possible causes include:

- Temporary network disruption
- High CPU utilization
- Temporarily unresponsive kubelet
- Control plane connectivity issues

Immediate replacement could cause unnecessary disruptions or duplicate workloads.

### Node Replacement

Kubernetes does not automatically provision replacement infrastructure by default.

Replacement Pods are scheduled onto existing healthy nodes if sufficient resources are available.

Otherwise, they remain Pending.

Additional infrastructure automation can provide node provisioning or replacement:

- Cluster Autoscaler
- Karpenter
- AWS EC2 Auto Scaling Groups

Pod self-healing and node self-healing are separate mechanisms.

---

## Incident 1 — Invalid Container Image

### Scenario

The Deployment references a nonexistent image tag:

```yaml
image: resiliencelab-api:nonexistent-resiliencelab-tag
```

### Observations

| Question | Answer |
|---|---|
| Reported container waiting reason | ErrImagePull |
| Was the Pod successfully scheduled? | Yes |
| Was the image successfully retrieved? | No |
| Would deleting the Pod fix the problem? | No |
| Root cause | Invalid image reference |

Deleting the Pod does not resolve the underlying problem because the ReplicaSet creates another Pod using the same incorrect configuration.

### Diagnosis

```bash
kubectl get pods
kubectl describe pod <pod-name>
docker images
```

### Resolution

Identify a valid image tag, correct the Deployment configuration and apply it.

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/api
```

### ErrImagePull vs ImagePullBackOff

- ErrImagePull indicates an unsuccessful image pull attempt.
- ImagePullBackOff indicates that Kubernetes is delaying subsequent image pull attempts.

Successful Pod scheduling does not guarantee successful container startup.

---

## Container Image Management in kind

kind nodes have their own container runtime and image storage.

An image built using Docker on the host machine is not automatically available inside kind nodes.

```bash
docker build -t resiliencelab-api:v5 ./services/api

kind load docker-image resiliencelab-api:v5
```

For a named cluster:

```bash
kind load docker-image resiliencelab-api:v5 --name <cluster-name>
```

Deployment configuration:

```yaml
image: resiliencelab-api:v5
imagePullPolicy: IfNotPresent
```

### Image Pull Policies

| Policy | Behavior |
|---|---|
| Always | Contacts the registry to resolve the image digest on container startup |
| IfNotPresent | Pulls the image only if it is unavailable locally on the node |
| Never | Uses only locally available images |

Always does not necessarily download all image layers again because cached layers may be reused.

Never fails if the required image is not available on the node.

---

## Image Updates and Running Containers

Rebuilding an image with an existing tag does not automatically update running containers.

For example:

```bash
docker build -t resiliencelab-api:v5 ./services/api
kind load docker-image resiliencelab-api:v5
```

Existing containers continue running the original image.

Since the Deployment's Pod template still references v5, Kubernetes does not automatically initiate a rollout.

### Solution 1 — Restart the Deployment

```bash
kubectl rollout restart deployment/api
```

Replacement Pods can use the newly loaded image when the appropriate image pull policy is configured.

### Solution 2 — Use a New Image Tag

```bash
docker build -t resiliencelab-api:v6 ./services/api
kind load docker-image resiliencelab-api:v6
```

Update the Deployment:

```yaml
image: resiliencelab-api:v6
```

Apply the configuration:

```bash
kubectl apply -f deployment.yaml
```

Using unique image tags provides:

- Version traceability
- Predictable deployments
- More reliable rollbacks
- Easier troubleshooting

Immutable image digests provide stronger guarantees than reusable tags.

---

## kubectl apply vs kubectl rollout

kubectl apply creates or updates Kubernetes resources according to the supplied declarative configuration.

kubectl rollout manages and observes workload rollouts.

| Command | Responsibility |
|---|---|
| kubectl apply -f deployment.yaml | Apply desired configuration |
| kubectl rollout restart deployment/api | Trigger a restart |
| kubectl rollout status deployment/api | Monitor rollout progress |
| kubectl rollout history deployment/api | View revision history |
| kubectl rollout undo deployment/api | Roll back to a previous revision |

### Deployment Behavior

| Action | Result |
|---|---|
| Apply unchanged YAML | No new rollout |
| Change image tag and apply | New rollout |
| Change environment variables in the Pod template and apply | New rollout |
| Change replica count and apply | Scaling |
| Rebuild an image with the same tag and apply unchanged YAML | No new rollout |
| Execute rollout restart | New rollout |

A Deployment rollout is triggered when its Pod template changes.

Not every configuration change triggers a rollout.

---

## Incident 2 — API Server Failure

### Scenario

The Kubernetes API server becomes completely unavailable.

### Expected Behavior

| Operation | Expected Result |
|---|---|
| Existing application containers | Continue running |
| New Deployment requests | Fail |
| Scheduling new Pods | Cannot complete |
| Controller reconciliation | Cannot complete |
| kubectl get pods | Fails |
| Existing application traffic | Generally continues |
| Restarting an existing crashed container | Can succeed |
| Creating a replacement Pod | Fails |

### Why Scheduling Fails

The scheduler depends on the API server to:

- Discover unscheduled Pods.
- Retrieve node and resource information.
- Record scheduling decisions.

### Why Controller Reconciliation Fails

Controllers depend on the API server to observe cluster state and create, update or delete Kubernetes resources.

Even if a controller has cached cluster information, it cannot persist changes without an available API server.

### Why kubectl Fails

kubectl communicates with the API server for both read and write operations.

It does not directly query etcd or individual worker nodes for normal Kubernetes resource operations.

---

## Control Plane vs Data Plane

The control plane manages the desired state of the cluster.

The data plane runs application workloads and handles application traffic.

| Control Plane | Data Plane |
|---|---|
| Scheduling | Running application containers |
| Resource management | Serving application requests |
| Controller reconciliation | Pod-to-Pod communication |
| Cluster state management | Existing traffic forwarding |

Existing applications can continue running during a control plane outage because application traffic does not normally pass through the Kubernetes API server.

However, existing networking and application dependencies must remain functional.

Prolonged control plane outages may prevent networking updates, scaling and recovery from additional failures.

---

## Container Recovery During API Server Failure

If a container crashes while the API server is unavailable, the kubelet can restart it using the Pod configuration it already knows.

```mermaid
flowchart LR
    KL[Kubelet] -->|CRI| CR[Container Runtime]
    CR --> C[Restart Container]
```

The kubelet does not need to request permission from the API server for every container restart.

However, the ReplicaSet controller cannot create an entirely new Pod because creating a Pod requires an API server operation.

### Key Distinction

- Local container recovery can continue without the API server.
- Cluster-level Pod reconciliation requires the API server.

---

## etcd Failure

etcd is the persistent storage layer of Kubernetes.

It stores Kubernetes resource objects, including:

- Deployments
- ReplicaSets
- Pods
- Services
- ConfigMaps
- Secrets
- RBAC configurations
- Node information

If etcd becomes completely unavailable, the API server cannot persist configuration changes.

```mermaid
flowchart TD
    K[kubectl apply] --> API[API Server]
    API --> E[etcd Unavailable]
    E --> F[Configuration Cannot Be Persisted]
```

Therefore, configuration-changing operations such as kubectl apply cannot successfully complete.

Existing application containers may continue running because their execution does not directly depend on etcd.

---

## etcd Backup and Disaster Recovery

Backing up etcd allows administrators to restore the Kubernetes cluster state recorded at the time of the backup.

After restoration, controllers reconcile workloads toward the restored desired state.

### Example

Yesterday's backup contains:

```yaml
replicas: 3
```

Today, the Deployment was scaled to five replicas.

If etcd is restored from yesterday's backup, Kubernetes reconciles toward three replicas.

Changes made after the backup are lost unless reapplied.

### What etcd Backups Do Not Include

- Container images
- Application database contents
- Persistent volume contents
- External infrastructure data

These require separate backup strategies.

Because etcd contains sensitive information such as Kubernetes Secrets, its backups must be securely stored and access-controlled.

---

## RPO and RTO

### Recovery Point Objective (RPO)

The maximum acceptable data loss measured in time.

If etcd is backed up every 24 hours, the potential data loss can approach 24 hours, assuming successful backups.

If the required RPO is 15 minutes, backups must be frequent enough to maintain a recoverable point within that interval.

A shorter backup interval provides a safety margin.

### Recovery Time Objective (RTO)

The maximum acceptable duration of service disruption before recovery.

If the RTO is 30 minutes but recovery takes 45 minutes, the recovery objective has not been met.

| Objective | Question |
|---|---|
| RPO | How much data loss is acceptable? |
| RTO | How long can the system remain unavailable? |

Backups must be monitored and restoration procedures must be tested regularly.


---

## 22. Key Takeaways

1. Kubernetes manages workloads through declarative configuration and continuous reconciliation.

2. The API server is the central communication interface for Kubernetes components.

3. etcd stores cluster state but does not perform scheduling or reconciliation.

4. The scheduler selects nodes, while the kubelet manages container lifecycles on those nodes.

5. Container restarts and Pod replacements are different recovery mechanisms.

6. Standalone Pods are not automatically recreated after deletion.

7. Containers within the same Pod share a network namespace.

8. Kubernetes self-healing does not automatically provide infrastructure replacement.

9. Images built on the host must be made available to kind nodes.

10. Updating an image without changing its tag does not automatically trigger a rollout.

11. Existing workloads can continue running during a control plane outage.

12. The kubelet can restart existing containers without an available API server.

13. Cluster-level reconciliation requires a functional API server.

14. High availability does not replace backups.

15. etcd backups protect cluster state, not application data.

16. RPO and RTO define different disaster recovery requirements.