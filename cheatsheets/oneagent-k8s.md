# OneAgent and Kubernetes cheatsheet

## OneAgent
| Mode | Gives you | Licensed as (DPS) |
|---|---|---|
| Full-Stack | code-level traces, services, everything below | Full-Stack Monitoring |
| Infrastructure | hosts, processes, network, logs, extensions | Infrastructure Monitoring |
| Discovery | lightweight inventory and basic metrics | Foundation & Discovery |

- Restart processes after installing OneAgent for deep (code-level) monitoring and RUM injection.
- ActiveGate types: **Environment** (what SaaS needs) and **Cluster** (Managed).
- Check what's supported (OS, runtimes, versions) in the technology support matrix before promising coverage.

## Dynatrace Operator (v1.11.1, December 2026)
```bash
helm upgrade dynatrace-operator oci://public.ecr.aws/dynatrace/dynatrace-operator \
  --install --namespace dynatrace --create-namespace --rollback-on-failure   # Helm 4; --atomic on Helm 3
kubectl -n dynatrace create secret generic dynakube \
  --from-literal=apiToken=<operator token> --from-literal=dataIngestToken=<ingest token>
kubectl apply -f dynakube.yaml
kubectl get dynakube -n dynatrace
```
- Secret name = DynaKube name; keys `apiToken` and `dataIngestToken`.
- `apiUrl`: `https://<env-id>.live.dynatrace.com/api`.
- DynaKube API versions served: `v1beta5` and `v1beta6` (storage). Use the samples **from the tag you deploy**, not `main`.

## Deployment options
| Option | DynaKube | What runs |
|---|---|---|
| Platform monitoring | `activeGate` with `kubernetes-monitoring` (no `oneAgent` section) | cluster/workload metrics, events, topology |
| + Application observability | `oneAgent.applicationMonitoring` | code modules injected into selected pods |
| + Full-stack | `oneAgent.cloudNativeFullStack` | host OneAgent + injection |
`classicFullStack` is deprecated.

## ActiveGate capabilities
`routing`, `kubernetes-monitoring`, `dynatrace-api`, `metrics-ingest`, `debugging` (Live Debugger)

## Troubleshooting
| Symptom | Check |
|---|---|
| Pods not injected | webhook running? namespace selected? pod created after webhook? |
| DynaKube not Running | `kubectl describe dynakube -n dynatrace`, operator logs, token permissions |
| Manifest rejected | apiVersion served? fields valid for that version? `python tools/validate_dynakube.py file.yaml` |
| No cluster data | ActiveGate `kubernetes-monitoring` capability, network egress to the environment |
