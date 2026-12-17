# Resources

## Official
| Resource | Use for |
|---|---|
| Documentation: https://docs.dynatrace.com/ | the source of truth; many pages also exist as plain markdown under `docs.dynatrace.com/latest/....md` |
| What's new / changelog: https://docs.dynatrace.com/docs/whats-new | renames, deprecations, new apps (Dynatrace ships every two weeks) |
| DQL reference: https://docs.dynatrace.com/latest/reference/dynatrace-query-language.md | commands, functions, operators |
| Semantic Dictionary: https://docs.dynatrace.com/latest/reference/semantic-dictionary.md | standard field names |
| Playground: https://www.dynatrace.com/signup/playground/ | free shared environment with demo data |
| Free trial: https://www.dynatrace.com/signup/ | 15 days, no credit card |
| Developer portal: https://developer.dynatrace.com/ | AppEngine, SDKs, `dt-app` |
| Dynatrace University: https://university.dynatrace.com/ | official training and certification |
| Community: https://community.dynatrace.com/ | questions, product ideas, troubleshooting threads |
| Hub: inside your environment | apps, extensions, integrations |

## Open source
| Project | What |
|---|---|
| https://github.com/Dynatrace/dynatrace-operator | Kubernetes Operator, CRDs, samples (use the samples from the tag you deploy) |
| https://github.com/Dynatrace/dynatrace-otel-collector | Dynatrace OTel Collector distribution |
| https://github.com/Dynatrace/dynatrace-configuration-as-code | Monaco |
| https://github.com/dynatrace-oss/terraform-provider-dynatrace | Terraform provider |
| https://github.com/dynatrace-oss/dynatrace-mcp | local MCP server |
| https://github.com/Dynatrace/dtctl | dtctl CLI |

## Standards
| Spec | Why |
|---|---|
| OpenTelemetry: https://opentelemetry.io/docs/ | instrumentation, Collector, OTLP |
| OTel semantic conventions: https://opentelemetry.io/docs/specs/semconv/ | HTTP, DB, GenAI attribute names |
| W3C Trace Context: https://www.w3.org/TR/trace-context/ | `traceparent` propagation |
| Google SRE Workbook, alerting on SLOs: https://sre.google/workbook/alerting-on-slos/ | burn-rate alerting |
| CloudEvents: https://cloudevents.io/ | bizevent ingest format |

## How to stay current
1. Skim the changelog every two weeks.
2. When something in this repo disagrees with the docs, trust the docs and update FACT-CHECK.md.
3. Prefer `docs.dynatrace.com/latest/...` pages over blog posts; check a blog post's date and whether it's about Classic.
