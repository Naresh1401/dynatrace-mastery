# Module 03: OneAgent and ActiveGate

> **Goal:** deploy, configure and troubleshoot the two components you install yourself.

## Why it matters
OneAgent is why Dynatrace "just works": install once per host and you get processes, services, traces, logs and metrics without code changes. Most "Dynatrace shows nothing" tickets are OneAgent or network issues. Pros fix them in minutes.

## 1. OneAgent: what it is
- **One installer per host** (Linux, Windows, AIX...) or per Kubernetes node/pod (Module 04).
- An **OS module** (host and process metrics, network, logs) plus **code modules** that it injects into supported runtimes (Java, .NET, Node.js, PHP, Go and others; always check the current *technology support* matrix for your exact versions) to capture traces (OneAgent calls them **PurePaths**), method hotspots and errors.
- Auto-discovery: processes are grouped into **process groups**, and the requests they serve become **services**.
- Injection only takes effect for processes **started after** OneAgent is installed. *Restart your apps.* This is the most-forgotten step.

## 2. Monitoring modes

| Mode | Gives you | Does not give you | Licensing (DPS) |
|---|---|---|---|
| **Full-Stack** | everything: tracing, profiling, code-level visibility, process injection, infra, logs | | Full-Stack Monitoring (host memory GiB-hours) |
| **Infrastructure** | hosts, processes, infrastructure metrics, log monitoring, AIOps; injection into Java backing services and runtime metrics | distributed tracing, profiling | Infrastructure Monitoring |
| **Discovery** | basic host and process metrics, topology, host health | extensions, custom metrics, tracing | Foundation & Discovery (**DPS only**) |

Dynatrace's own recommendation: **Full-Stack** for business-critical applications, **Infrastructure** for critical infrastructure (databases, queues), **Discovery** for everything else. Application Security and Live Debugger are opt-in features in all modes.

## 3. Installing (the real-world sequence)
1. In the UI, open the OneAgent deployment page, pick the platform, and generate the installer command (it embeds your environment URL and an installer token).
2. Run it on the host (root/admin). Choose the **monitoring mode** and, ideally, a **host group** at install time. Changing it later means re-running with parameters.
3. **Restart the application processes** you want deep-monitored.
4. Verify: the host appears in **Infrastructure & Operations**, processes appear, and after traffic, services appear in **Services**.

Install-time parameters to know: host group, monitoring mode, network zone, proxy, host tags/properties. Settle the **naming and tagging** plan *before* mass rollout (Module 19); host groups are hard to change on thousands of hosts.

## 4. Organising what OneAgent finds
- **Host groups**: a host belongs to one group; used to apply settings per environment (e.g. `trailkart-prod`). Set at install.
- **Process group detection rules**: control how processes are grouped (e.g. split one Java app into per-tenant groups using an environment variable).
- **Tags**: key/value labels, applied automatically by rules (from host groups, cloud tags, K8s labels, env vars) or manually. Rule-based tags scale; manual tags don't.
- **Ownership**: assign teams to entities so problems route to the right people (Ownership app).
- **Service detection / naming rules**: fix generic service names ("Requests to unknown"), merge or split services.

## 5. ActiveGate
A Java service you run in your network. Types: **Environment ActiveGate** (belongs to one environment; the only kind you need for SaaS) and **Cluster ActiveGate** (Managed).

Purposes:
- **Route OneAgent traffic**: hosts without internet access send to the ActiveGate, which forwards. Compresses and buffers.
- **Monitor cloud and remote technologies**: AWS, Azure, VMware, Kubernetes API...
- **Run extensions remotely**: SNMP, SQL, Prometheus scraping and so on, executed by the Extension Execution Controller.
- **Run private synthetic monitors** (a Synthetic-enabled ActiveGate).
- **Dynatrace API** endpoint inside your network.
- **z/OS traffic** routing.

**Network zones** tell OneAgents which ActiveGates to prefer (e.g. same data centre), avoiding cross-region traffic.

## 6. Troubleshooting checklist (memorise this)
| Symptom | Check |
|---|---|
| Host doesn't appear | outbound HTTPS to the environment or ActiveGate? proxy? installer token valid? OneAgent service running? |
| Host appears, no services | processes restarted after install? Full-Stack mode? technology supported and deep monitoring enabled for that process group? |
| Services appear, traces broken between them | a proxy or message queue stripping headers? unsupported framework? mixing OneAgent and OTel without trace-context propagation? |
| Data gaps | ActiveGate overloaded? network zone misconfigured? host overloaded (OneAgent self-protects)? |
| Logs missing | log monitoring enabled in this mode? log source detected or configured? ingest rules and OpenPipeline routing (Module 08)? |

OneAgent writes diagnostics (support archive) that Dynatrace support will ask for. Know where to collect it.

## Hands-on (trial environment)
1. Start an Ubuntu VM (or a cloud instance), install OneAgent in **Full-Stack** mode with host group `trailkart-lab`.
2. Run TrailKart **without Docker** on that VM (`python -m trailkart.serve ...` x3) and generate load (`python loadgen.py`).
3. Find the three Python processes OneAgent discovers. Check the technology support matrix: does your OneAgent version give you *code-level* services for this Python stack, or process-level visibility only? Then point TrailKart's OTel exporter at your tenant (Module 07) and compare what each source gives you. Knowing where OneAgent and OTel overlap and where they leave gaps is a classic interview topic.
4. Switch the host to **Infrastructure** mode and note what disappears.

## Pro tips & traps
- Roll out in waves: non-prod → one prod cluster → everything, watching overhead and alert noise each wave.
- Don't run two APM agents that both inject into the same JVM/runtime unless documented as compatible.
- Tag from **sources of truth** (cloud tags, K8s labels, CMDB), not by hand.
- Keep OneAgent auto-update on in non-prod; use update windows in prod.

## Check yourself
<details><summary>1. OneAgent was installed an hour ago, the host is visible, but the Java service isn't. Most likely cause?</summary>The Java process wasn't restarted after installation, so the code module was never injected (or the host is in Infrastructure/Discovery mode).</details>
<details><summary>2. Which mode for a PostgreSQL server you care about but don't need traces for?</summary>Infrastructure mode, per Dynatrace's recommendation for critical infrastructure such as databases and queues.</details>
<details><summary>3. Hosts in a locked-down subnet can't reach the internet. What do you deploy?</summary>An Environment ActiveGate they can reach (routing), with network zones so they prefer it.</details>
<details><summary>4. Discovery mode is greyed out. Why might that be?</summary>Discovery mode is available only on the Dynatrace Platform Subscription (DPS) licensing model.</details>

## Sources
- OneAgent monitoring modes: https://docs.dynatrace.com/docs/platform/oneagent/monitoring-modes/monitoring-modes
- ActiveGate overview: https://docs.dynatrace.com/docs/ingest-from/dynatrace-activegate
