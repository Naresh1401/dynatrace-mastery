"""The agent's telemetry must use the official GenAI names. If the conventions
change (they are still in development), these tests are where you find out.
"""

import warnings

import pytest
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from opentelemetry.semconv._incubating.attributes import gen_ai_attributes as GA
    from opentelemetry.semconv._incubating.metrics import gen_ai_metrics as GM

from gear_advisor import AGENT_NAME, MODEL, GearAdvisor


@pytest.fixture
def run():
    spans, reader = InMemorySpanExporter(), InMemoryMetricReader()
    tp = TracerProvider()
    tp.add_span_processor(SimpleSpanProcessor(spans))
    advisor = GearAdvisor(tp, MeterProvider(metric_readers=[reader]))
    answer = advisor.ask("I need a tent and a stove for a weekend trip", conversation_id="conv-1")
    return answer, spans.get_finished_spans(), reader


def test_answer_uses_the_tool_result(run):
    answer, _, _ = run
    assert "Ridge 2-person tent" in answer and "Pocket camp stove" in answer and "$298.00" in answer


def test_span_tree_and_names(run):
    _, spans, _ = run
    by_name = {s.name: s for s in spans}
    root = by_name[f"invoke_agent {AGENT_NAME}"]
    assert root.parent is None
    assert [s.name for s in spans if s.parent and s.parent.span_id == root.context.span_id] == [
        f"chat {MODEL}", "execute_tool search_catalog", f"chat {MODEL}"
    ]
    assert by_name[f"chat {MODEL}"].kind is SpanKind.CLIENT
    assert by_name["execute_tool search_catalog"].kind is SpanKind.INTERNAL


def test_attribute_names_match_the_semantic_conventions_package(run):
    _, spans, _ = run
    root = [s for s in spans if s.parent is None][0]
    chats = [s for s in spans if s.attributes.get(GA.GEN_AI_OPERATION_NAME) == "chat"]
    tool = [s for s in spans if s.attributes.get(GA.GEN_AI_OPERATION_NAME) == "execute_tool"][0]

    assert root.attributes[GA.GEN_AI_OPERATION_NAME] == GA.GenAiOperationNameValues.INVOKE_AGENT.value
    assert root.attributes[GA.GEN_AI_AGENT_NAME] == AGENT_NAME
    assert root.attributes[GA.GEN_AI_CONVERSATION_ID] == "conv-1"
    for chat in chats:
        for key in (GA.GEN_AI_PROVIDER_NAME, GA.GEN_AI_REQUEST_MODEL, GA.GEN_AI_RESPONSE_MODEL,
                    GA.GEN_AI_RESPONSE_ID, GA.GEN_AI_USAGE_INPUT_TOKENS, GA.GEN_AI_USAGE_OUTPUT_TOKENS,
                    GA.GEN_AI_RESPONSE_FINISH_REASONS):
            assert key in chat.attributes, key
        assert GA.GEN_AI_SYSTEM not in chat.attributes, "gen_ai.system is deprecated"
    assert [c.attributes[GA.GEN_AI_RESPONSE_FINISH_REASONS] for c in chats] == [("tool_calls",), ("stop",)]
    assert tool.attributes[GA.GEN_AI_TOOL_NAME] == "search_catalog"
    assert tool.attributes[GA.GEN_AI_TOOL_CALL_ID].startswith("call_")


def test_token_metric_matches_span_attributes(run):
    _, spans, reader = run
    span_tokens = {"input": 0, "output": 0}
    for s in spans:
        span_tokens["input"] += s.attributes.get(GA.GEN_AI_USAGE_INPUT_TOKENS, 0)
        span_tokens["output"] += s.attributes.get(GA.GEN_AI_USAGE_OUTPUT_TOKENS, 0)

    metric_tokens = {"input": 0, "output": 0}
    names = set()
    for rm in reader.get_metrics_data().resource_metrics:
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                names.add(m.name)
                if m.name == GM.GEN_AI_CLIENT_TOKEN_USAGE:
                    for p in m.data.data_points:
                        metric_tokens[p.attributes[GA.GEN_AI_TOKEN_TYPE]] += p.sum
    assert {GM.GEN_AI_CLIENT_TOKEN_USAGE, GM.GEN_AI_CLIENT_OPERATION_DURATION} <= names
    assert metric_tokens == span_tokens and span_tokens["input"] > 0


def test_unknown_tool_is_recorded_as_an_error():
    spans = InMemorySpanExporter()
    tp = TracerProvider()
    tp.add_span_processor(SimpleSpanProcessor(spans))
    advisor = GearAdvisor(tp, MeterProvider())
    with pytest.raises(KeyError):
        advisor._run_tool({"id": "call_x", "name": "delete_everything", "arguments": {}})
    span = spans.get_finished_spans()[0]
    assert span.status.status_code.name == "ERROR"
    assert span.attributes["error.type"] == "UnknownTool"
