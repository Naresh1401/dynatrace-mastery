# Module 16: Application security

> **Goal:** use the same agents and data you already have for observability to find vulnerable code that is actually running, block attacks, check posture, and hunt threats.

## Why observability data helps security
A scanner reports every vulnerable library in a repository. Dynatrace sees what is **loaded and running in production**, whether it's **exposed to the internet**, and whether it **reaches sensitive data**. That turns 2,000 findings into the 20 that matter.

## 1. The capabilities
| Capability | What it does |
|---|---|
| **Runtime Vulnerability Analytics (RVA)** | detects vulnerable third-party libraries and runtime components (and code-level vulnerabilities in supported runtimes) in running processes, and prioritises them with runtime context: exposure, data reachability, whether the vulnerable function is in use |
| **Runtime Application Protection (RAP)** | detects, and can block, attacks such as injection against monitored applications, at runtime |
| **Security Posture Management (SPM / XSPM)** | checks configuration against benchmarks: CIS checks for Kubernetes are on by default; DORA, NIST and DISA STIG checks can be enabled |
| **Vulnerabilities** app | the prioritised list and its details |
| **Threats & Exploits** app | attacks detected by RAP |
| **Investigations** app | DQL-based threat hunting and forensics over Grail |
| **Threat Observability** | security events from Dynatrace and third-party tools in one place |

Security events land in the `default_securityevents` bucket (1-year retention) and are queried as `security.events`. Third-party findings (scanners, cloud security tools) can be ingested through OpenPipeline's security events scope.

```dql
fetch security.events, from: -7d
| summarize events = count(), by: { event.type }
| sort events desc
```

## 2. Prioritising a vulnerability: the pro questions
1. Is the vulnerable component **loaded in a running process**, or just present on disk?
2. Is the process **reachable from the internet**?
3. Can it reach **sensitive data** (a database)?
4. Is the vulnerable **function actually used**?
5. Is there a **known exploit**? A fix version?

A "critical" CVE that's not loaded and not exposed can wait; a "medium" one on an internet-facing service with database access may not.

## 3. Shift-left with the same data
- Add a **"no new critical vulnerabilities"** objective to your release guardian (Module 13), so a deployment that introduces one is stopped.
- Raise a ticket automatically from a workflow on new vulnerabilities (Module 14).
- The MCP server's *List vulnerabilities* tool lets assistants and IDE agents query findings (Module 18).

## 4. Threat hunting
Investigations work like Notebooks for security: start from an indicator (an IP, a user agent, a suspicious log line), pivot through logs, spans and security events with DQL, and keep the trail as evidence.
```dql
fetch logs, from: -24h
| filter matchesPhrase(content, "Failed password")
| parse content, "LD 'from ' IPADDR:src_ip"
| summarize attempts = count(), by: { src_ip }
| filter attempts > 20
| sort attempts desc
```

## Hands-on (trial)
1. Enable application security features in your trial (they may need to be switched on per environment and are licensed separately under DPS).
2. Deploy a deliberately old library version in a throwaway app (never in a shared environment), and watch it appear in **Vulnerabilities**. Note the runtime context Dynatrace adds.
3. On a Kubernetes trial cluster, open the posture results and fix one failing CIS check.
4. Write an Investigations query that finds the top source IPs for 4xx responses on TrailKart's storefront.

## Pro tips & traps
- Security features consume licence; scope them to the environments that need them.
- Treat RAP blocking like any production change: start in **monitor** mode, review, then block.
- Keep security events' longer retention in mind when you design bucket permissions (Module 19): not everyone who reads logs should read security events.

## Check yourself
<details><summary>1. Two CVEs: critical but the library isn't loaded; medium on an internet-exposed service with DB access. Which first?</summary>Usually the medium one: it's running, exposed and near sensitive data. Runtime context beats raw CVSS.</details>
<details><summary>2. How do you stop a release that adds a critical vulnerability?</summary>A release-validation objective (guardian or workflow gate) that queries new critical vulnerabilities for the deployed service and fails the gate.</details>
<details><summary>3. Which posture checks are on by default for Kubernetes?</summary>CIS; DORA, NIST and DISA STIG are optional.</details>

## Sources
- Application Security: https://docs.dynatrace.com/docs/secure
- Runtime Vulnerability Analytics: https://docs.dynatrace.com/docs/secure/application-security/vulnerability-analytics
- Security Posture Management: https://docs.dynatrace.com/docs/secure/xspm
