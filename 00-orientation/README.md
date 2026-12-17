# Module 00: Orientation

> **Goal:** know what Dynatrace is, what "pro" means, how this course works, and get a place to practise today.

## 1. What Dynatrace is, in one paragraph

Dynatrace is an **observability and security platform**. You put data in (traces, metrics, logs, events, user sessions, business events), and it
1. stores it all in one data lakehouse (**Grail**),
2. understands how everything is connected (**Smartscape**, a live dependency graph),
3. finds what is wrong and why (**Dynatrace Intelligence**, the AI layer formerly branded **Davis AI**), and
4. lets you act on it (**Workflows**, **AppEngine** apps, APIs).

Most tools stop at "store and chart". Dynatrace's selling point is the second and third steps: automatic topology and causal root-cause analysis. That is why a Dynatrace pro spends less time building dashboards and more time **getting good data in, shaping it, and turning answers into automation**.

## 2. What "pro" means (the bar this course aims at)

| Level | You can... |
|---|---|
| **User** | find a slow service, read a trace, open a problem, run a saved query |
| **Practitioner** | deploy OneAgent / the Kubernetes Operator, write DQL from scratch, build dashboards, tune alerting |
| **Engineer** | ingest anything (OTel, logs, APIs), shape it with OpenPipeline, define SLOs, automate with Workflows, manage config as code |
| **Pro / architect** | design a tenant for a whole organisation: IAM, segments, buckets and retention, cost (DPS), naming and tagging, rollout strategy, and lead incidents with Dynatrace as the source of truth |

Modules 00–06 get you to *practitioner*. 07–15 to *engineer*. 16–23 to *pro*.

## 3. The platform has changed a lot. Read this first.

Dynatrace moved from its **Classic** product to **Latest Dynatrace** (the Grail-based, app-based platform, sometimes called "Gen3"). Many blog posts, courses and Stack Overflow answers are written for Classic. When something you read doesn't match what you see, check **[whats-changed.md](whats-changed.md)** first.

## 4. Where to practise

| Option | Cost | What you get | Use it for |
|---|---|---|---|
| **Dynatrace Playground** | free | a shared demo environment with realistic sample data, no install | DQL (Modules 05–06), exploring apps, dashboards, problems |
| **Free trial** | free for **15 days**, no credit card | your own environment | sending *your* data: OneAgent, Kubernetes, OTel, logs (Modules 03–04, 07–08) |
| **This repo's local labs** | free | TrailKart app + OTel Collector, tests that run offline | understanding telemetry before it ever reaches Dynatrace |
| **Learn DQL** app (Hub) | free | guided DQL exercises, can run in the Playground | extra DQL drills |

> Trial tip: start the 15-day trial only **after** Module 02, with TrailKart ready to send data (Module 07). Don't waste trial days reading.
> The Azure Marketplace version of Dynatrace has a separate, longer trial, if your company is on Azure.

## 5. The running example: TrailKart

Every lab uses **TrailKart**, a small fictional outdoor-gear store made of three services:

```mermaid
flowchart LR
  U[Shopper / loadgen] -->|POST /checkout| S[storefront]
  S -->|POST /orders| C[checkout]
  C -->|SQL| D[(inventory DB)]
  C -->|POST /charge| P[payments]
  P -->|authorize card| G[(fake payment gateway)]
```

It is instrumented with OpenTelemetry, has a **chaos switch** for slowdowns, failures and an N+1 query bug, and its tests prove what Dynatrace will receive. See [labs/trailkart](../labs/trailkart/README.md).

## 6. How each module is built

Every module README has the same shape:
1. **Why it matters**: the job this skill does for you.
2. **Concepts**: plain-English explanations, diagrams, the vocabulary.
3. **Hands-on**: Playground, trial, or local lab steps.
4. **Pro tips & traps**: what experienced people know.
5. **Check yourself**: questions with hidden answers.
6. **Sources**: official docs pages to go deeper (and to re-check, because Dynatrace ships every two weeks).

## 7. Set up your machine (15 minutes)

```bash
git clone <this repo> && cd dynatrace-mastery
python3 -m venv .venv && source .venv/bin/activate     # Python 3.12 recommended
pip install -r requirements.txt
make test            # runs every offline lab and checker (see Makefile)
```

You need **Docker** for the TrailKart stack, and optionally **kind** + **kubectl** for Module 04.

## Check yourself

<details><summary>1. What are the four jobs of the platform in this module's one-paragraph summary?</summary>
Store all data in one place (Grail), understand connections (Smartscape), find the problem and the cause (Dynatrace Intelligence), act (Workflows, apps, APIs).
</details>

<details><summary>2. Why should you not start the free trial on day one?</summary>
It lasts 15 days. Learn the concepts (and practise DQL in the free Playground) first, then start the trial when you have data ready to send.
</details>

<details><summary>3. You find a tutorial that tells you to create a management zone to filter a dashboard. What should you suspect?</summary>
It is written for Classic Dynatrace. In Latest Dynatrace, filtering is done with segments and access control with IAM policies (Module 19). See whats-changed.md.
</details>

## Sources
- Get started / try it free: https://docs.dynatrace.com/docs/discover-dynatrace/get-started
- Free trial and Playground: https://www.dynatrace.com/try-free/
- Learn DQL (Hub): https://www.dynatrace.com/hub/detail/learn-dql/
- What is Dynatrace (platform overview): https://docs.dynatrace.com/docs/discover-dynatrace/platform
