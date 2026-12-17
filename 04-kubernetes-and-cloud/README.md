# Module 04: Kubernetes and cloud

> **Goal:** choose the right Kubernetes observability option, deploy it with the Dynatrace Operator, validate your manifests, and understand how cloud platforms are monitored.

## Why it matters
Most new Dynatrace deployments are on Kubernetes. Choosing the wrong mode costs either visibility or money. Choosing the right one, and proving the manifest is valid *before* it reaches the cluster, is a pro skill.

## 1. The Dynatrace Operator and the DynaKube
- The **Dynatrace Operator** runs in the `dynatrace` namespace and manages everything else.
- You describe what you want in a **`DynaKube`** custom resource; the operator deploys OneAgents, ActiveGates, CSI driver, webhooks and so on to match.
- Latest release when checked (Dec 2026): **v1.11.1**. It serves DynaKube **`dynatrace.com/v1beta6`** (storage version) and **`v1beta5`**. Older apiVersions (`v1beta1`–`v1beta4`) are **rejected**, and old blog posts are full of them.

## 2. The three observability options (pick one per cluster)

| Option | DynaKube | What you get | DPS licensing | Manifest |
|---|---|---|---|---|
| **Platform monitoring only** | ActiveGate with `kubernetes-monitoring` | cluster, nodes, workloads, K8s events, via the Kubernetes API | pod-hours | [platform-only](manifests/dynakube-platform-only.yaml) |
| **+ Application observability** | `oneAgent.applicationMonitoring` | code modules injected into app pods only: traces, services, app metrics | container-hours | [application-observability](manifests/dynakube-application-observability.yaml) |
| **+ Full-Stack** | `oneAgent.cloudNativeFullStack` | node OneAgent (host, processes, network, logs) + app injection | host memory GiB-hours | [cloud-native-full-stack](manifests/dynakube-cloud-native-full-stack.yaml) |

- `classicFullStack` is **deprecated** (flagged Nov 2026). Migrate to `cloudNativeFullStack`.
- `hostMonitoring` (node agent without app injection) also exists, for host-only use cases.
- The **CSI driver** is how code modules are delivered efficiently to pods. It's opt-out for application observability and **mandatory for cloud-native full-stack** with CSI-based delivery. Newer clusters can use the **image-volume** delivery instead (v1beta6, feature annotation). Check the docs page for your Kubernetes version.

## 3. ActiveGate capabilities in the DynaKube

| Capability | Enables |
|---|---|
| `kubernetes-monitoring` | Kubernetes API monitoring (cluster, workloads, events) |
| `routing` | OneAgent traffic routed through this ActiveGate |
| `dynatrace-api` | calling the Dynatrace API through the ActiveGate (needs a custom TLS cert) |
| `metrics-ingest` | a metrics ingest endpoint in-cluster (needs a custom TLS cert) |
| `debugging` | Live Debugger module (Module 07) |

## 4. Tokens (Operator 1.10+: platform tokens on a service user)
The `dynakube` secret holds:

| Key | Token | Policy / scopes |
|---|---|---|
| `apiToken` | **Operator token** | "Kubernetes Operator": `fleet-management:activegate.connection-info:read`, `fleet-management:activegate.tokens:create`, `fleet-management:container-images:read`, `fleet-management:oneagent.connection-info:read`, `fleet-management:oneagents:download`, `settings:objects:read`, `settings:objects:write` |
| `dataIngestToken` | **Data ingest token** (needed for app observability / full-stack) | "Kubernetes Ingest": `openpipeline:logs:ingest`, `openpipeline:metrics:ingest`, `openpipeline:traces:ingest`, `storage:metrics:write` |

The Kubernetes onboarding wizard in the UI generates both for you.

## 5. Deploy (trial environment + kind)
```bash
kind create cluster --name trailkart
helm install dynatrace-operator oci://public.ecr.aws/dynatrace/dynatrace-operator \
  --create-namespace --namespace dynatrace --atomic          # Helm 4+: --rollback-on-failure
kubectl -n dynatrace create secret generic dynakube \
  --from-literal="apiToken=<OPERATOR_TOKEN>" --from-literal="dataIngestToken=<DATA_INGEST_TOKEN>"
# edit ENVIRONMENTID in the manifest first:
kubectl apply -f 04-kubernetes-and-cloud/manifests/dynakube-application-observability.yaml
kubectl get dynakube -n dynatrace          # wait for status Running
```
Then deploy TrailKart into the cluster (`kind load docker-image` the image built in Module 01, plus a Deployment per service) and watch it appear in the **Kubernetes** app and the **Services** app. Pods must be (re)created *after* the operator's webhook is running to get injected.

## 6. Validate manifests before they reach a cluster
```bash
python tools/validate_dynakube.py 04-kubernetes-and-cloud/manifests/*.yaml
```
This checks each DynaKube against the **CRD published with the operator release** (v1.11.1), *strictly*: unknown fields and retired apiVersions fail. Run it in CI. What it caught while this module was being built:
- `cloudNativeFullstack` (lower-case s) → rejected as an unknown field.
- `dynatrace.com/v1beta1` → not served by v1.11.1.
- The operator repo's **`main` branch samples** use a `selfMonitoring` field that the **released** v1.11.1 CRD doesn't have. Samples on `main` can be ahead of the release you run. **Always copy samples from the release tag**, not `main`.

What it *can't* catch: values the operator's admission webhook validates, such as a misspelled capability name. The API server (webhook) rejects those at apply time.

## 7. Cloud platforms
- The **Clouds** app covers AWS, Azure and Google Cloud: connect an account or subscription, and Dynatrace pulls the provider's metrics and resource inventory into Smartscape.
- Compute you control (VMs, nodes): OneAgent, for depth the provider APIs can't give (processes, traces).
- Managed services you can't install on (managed databases, queues, serverless): cloud integration metrics, plus OTel or OneAgent integrations where supported.
- Rule of thumb: **provider APIs for inventory and managed services, OneAgent/OTel for your code.**

## Pro tips & traps
- Pin the operator version and the CRD you validate against; upgrade deliberately (operator release notes list breaking changes and API-version support).
- Start with application observability in shared clusters you don't own the nodes of; full-stack where you own the nodes.
- Use a `namespaceSelector` to inject only into namespaces that opt in. Avoids surprises in `kube-system` and third-party namespaces.
- Resource requests: the operator samples give ActiveGate 6Gi for production clusters; size it to your cluster, not your laptop.

## Check yourself
<details><summary>1. Your team uses GKE Autopilot (no access to nodes) and wants traces. Which option?</summary>Platform monitoring + application observability (`applicationMonitoring`). No host agent is needed or possible.</details>
<details><summary>2. A colleague's DynaKube with `apiVersion: dynatrace.com/v1beta2` is rejected. Why, and what do you do?</summary>Operator v1.11.1 only serves v1beta5 and v1beta6. Convert the manifest to v1beta6 (field names changed between versions) and validate it against the CRD.</details>
<details><summary>3. Pods were running before the operator was installed and show no traces. Why?</summary>Injection happens at pod creation via the webhook. Restart (re-create) the pods.</details>
<details><summary>4. Which secret keys and tokens does cloudNativeFullStack need?</summary>`apiToken` (Operator token) and `dataIngestToken` (data ingest token) in the secret named like the DynaKube (`dynakube`).</details>

## Sources
- Kubernetes deployment options: https://docs.dynatrace.com/docs/ingest-from/setup-on-k8s/deployment
- DynaKube parameters: https://docs.dynatrace.com/docs/ingest-from/setup-on-k8s/reference/dynakube-parameters
- Tokens and permissions: https://docs.dynatrace.com/latest/ingest/setup-on-k8s/deployment/tokens-permissions.md
- Operator releases and samples: https://github.com/Dynatrace/dynatrace-operator/releases
