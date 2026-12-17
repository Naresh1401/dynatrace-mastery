# Module 18: AI observability and the Dynatrace MCP server

> **Goal:** observe LLM and agent workloads (latency, tokens, cost, tool calls, errors), and let AI agents query Dynatrace safely through MCP.

## Part A: observing AI workloads

### What to measure in an LLM/agent app
| Signal | Why |
|---|---|
| Latency per model call and per agent run | users wait on the slowest step |
| **Token usage** (input/output) per model, per feature | that's your bill |
| Tool calls: which, how often, failures | agents fail in tools more than in the model |
| Errors: rate limits, timeouts, refusals | reliability |
| Quality signals (evaluations, feedback) | "fast and cheap" can still be wrong |

### Instrumentation
- **OpenInference** instrumentation is Dynatrace's recommended path for AI workloads; the **OpenTelemetry GenAI semantic conventions** are the vendor-neutral alternative. Both export over OTLP like any other trace (Module 07).
- **OpenLLMetry** is supported until **31 January 2027**: plan migrations off it.
- Dynatrace's own evaluation tooling (`dt-evals` and the Evaluations tab) is being retired, with evaluation moving to **Arize AX**.

### OTel GenAI semantic conventions: the names
| Kind | Name |
|---|---|
| Span names | `invoke_agent {agent}`, `chat {model}`, `execute_tool {tool}` |
| `gen_ai.operation.name` | `chat`, `invoke_agent`, `execute_tool`, … |
| Provider | `gen_ai.provider.name` (`gen_ai.system` is **deprecated**) |
| Model | `gen_ai.request.model`, `gen_ai.response.model` |
| Usage | `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` |
| Metrics | `gen_ai.client.token.usage` (histogram, split by `gen_ai.token.type` = `input`/`output`), `gen_ai.client.operation.duration` |

Prompt and completion **content is not recorded by default**: it can hold personal data and it's large. Opt in deliberately, and mask.

### Lab: the gear advisor
[`labs/gear_advisor.py`](labs/gear_advisor.py) is a tiny tool-using agent with a **fake, deterministic model** (no API key, no cost) whose telemetry is shaped exactly like a real agent's:
```text
invoke_agent gear-advisor          (INTERNAL)
├── chat trailkart-mini            (CLIENT)   model asks for a tool
├── execute_tool search_catalog    (INTERNAL)
└── chat trailkart-mini            (CLIENT)   model answers
```
```bash
cd 18-ai-observability-and-mcp/labs
python gear_advisor.py "I need a tent and a stove for a weekend trip"
python -m pytest -q     # 5 tests: span tree, attribute names checked against the semconv package, token metrics
```
Point it at your trial with the OTLP environment variables from Module 07, then find the agent's traces and chart token usage per model.

```dql
fetch spans, from: -1h
| filter isNotNull(gen_ai.operation.name)
| summarize calls = count(), input_tokens = sum(gen_ai.usage.input_tokens), output_tokens = sum(gen_ai.usage.output_tokens), by: { gen_ai.operation.name, gen_ai.request.model }
```

## Part B: the Dynatrace MCP server
The **Model Context Protocol (MCP)** lets AI agents call tools. Dynatrace runs a **remote MCP server** for your environment, so an agent in an IDE or chat client can query Dynatrace with *your* permissions.

- Endpoint: `https://<env-name>.apps.dynatrace.com/platform-reserved/mcp-gateway/v0.1/servers/dynatrace-mcp/mcp`
- Auth: `Authorization: Bearer <token>`; a **platform token** is recommended. The token's owner needs `mcp-gateway:servers:invoke` and `mcp-gateway:servers:read`, plus permissions for whatever the tools read (e.g. storage permissions for queries).
- Tools include: *Generate query* (natural language → DQL), *Explain query*, *Run query* (up to 1,000 records), *List problems* (the 200 most recent), *Get problem details*, *Get entity by name / by ID*, *List Kubernetes events*, *List vulnerabilities*, *List compliance findings*, *List security events*, *Get security event details*, *Extract log patterns*, *Search documents*, *Search troubleshooting guides*, *Search support resources*, and analyzers such as *Predict timeseries*, *Detect timeseries novelty*, *Detect static / adaptive threshold violations*, *Detect seasonal anomalies*. Each tool also needs its own permissions (e.g. *Run query* needs `storage:buckets:read` plus table permissions).
- A typical client configuration (field names vary by client; check yours):
```json
{
  "mcpServers": {
    "dynatrace": {
      "type": "http",
      "url": "https://<env-name>.apps.dynatrace.com/platform-reserved/mcp-gateway/v0.1/servers/dynatrace-mcp/mcp",
      "headers": { "Authorization": "Bearer ${DT_PLATFORM_TOKEN}" }
    }
  }
}
```
- Dynatrace also publishes ready-made plugins for some clients, and there's an open-source **local** server (`@dynatrace-oss/dynatrace-mcp-server`) you run yourself.

### Using it responsibly
- **Least privilege**: give the agent a token for a service user with read-only, segment-scoped permissions. An agent can do whatever its token can.
- **Cost**: agents can run many queries. Watch query consumption (Module 19) and keep tool results small.
- **Verify**: treat generated DQL and conclusions like a junior colleague's: read the query, check the evidence.

## Check yourself
<details><summary>1. Your traces show `gen_ai.system="openai"`. What should new instrumentation emit?</summary>`gen_ai.provider.name`: `gen_ai.system` is deprecated.</details>
<details><summary>2. Which metric shows token spend split by input and output?</summary>`gen_ai.client.token.usage`, by `gen_ai.token.type`.</details>
<details><summary>3. An MCP client gets 403 from the Dynatrace MCP server. What do you check?</summary>The token owner's IAM permissions: `mcp-gateway:servers:invoke` / `mcp-gateway:servers:read`, and the storage permissions the tool needs.</details>
<details><summary>4. You use OpenLLMetry today. What's the plan?</summary>Migrate to OpenInference (recommended) or OTel GenAI semconv before support ends on 31 January 2027.</details>

## Sources
- AI observability: https://docs.dynatrace.com/latest/observe/ai-observability-for-generative-ai.md
- Dynatrace MCP server: https://docs.dynatrace.com/docs/discover-dynatrace/platform/davis-ai/dynatrace-mcp
- Local MCP server: https://github.com/dynatrace-oss/dynatrace-mcp
- OTel GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
