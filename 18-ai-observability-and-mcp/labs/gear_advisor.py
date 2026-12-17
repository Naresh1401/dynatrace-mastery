"""TrailKart "gear advisor": a tiny tool-using agent, instrumented with the
OpenTelemetry GenAI semantic conventions so Dynatrace can show it as an AI workload.

The model is fake and deterministic (no API key, no cost), but the telemetry is
shaped exactly like a real agent's:

    invoke_agent gear-advisor              (INTERNAL)  one per user question
    ├── chat trailkart-mini                (CLIENT)    model decides to call a tool
    ├── execute_tool search_catalog        (INTERNAL)  the tool runs
    └── chat trailkart-mini                (CLIENT)    model writes the answer

Attribute and metric names are the GenAI semantic conventions
(gen_ai.operation.name, gen_ai.provider.name, gen_ai.request.model,
gen_ai.usage.input_tokens, gen_ai.client.token.usage, ...). The tests check them
against the constants in the installed opentelemetry-semantic-conventions package.

Note: `gen_ai.system` is deprecated; use `gen_ai.provider.name`.
Prompt and completion text are NOT recorded by default (privacy and cost);
opt in deliberately if you need them.

    python gear_advisor.py "I need a tent and a stove for a weekend trip"
"""

from __future__ import annotations

import re
import sys
import time
import uuid
from dataclasses import dataclass, field

from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import SpanKind, Status, StatusCode

PROVIDER = "trailkart.local"  # a custom provider value; real ones are e.g. "openai", "anthropic", "aws.bedrock"
MODEL = "trailkart-mini"
AGENT_NAME = "gear-advisor"

CATALOG = {
    "tent": ("TK-TENT-2P", "Ridge 2-person tent", 249.00),
    "sleeping bag": ("TK-BAG-0C", "Summit 0C sleeping bag", 159.00),
    "stove": ("TK-STOVE-01", "Pocket camp stove", 49.00),
    "boots": ("TK-BOOT-42", "Switchback hiking boots", 189.00),
    "backpack": ("TK-PACK-40", "Daybreak 40L backpack", 129.00),
}


def count_tokens(text: str) -> int:
    """Crude stand-in for a tokenizer: words and punctuation."""
    return len(re.findall(r"\w+|[^\w\s]", text))


@dataclass
class ModelTurn:
    text: str
    finish_reason: str  # "tool_calls" or "stop"
    tool_call: dict | None = None
    response_id: str = field(default_factory=lambda: f"resp_{uuid.uuid4().hex[:10]}")


class FakeModel:
    """Turn 1: ask for a catalog search. Turn 2: answer using the tool result."""

    def complete(self, messages: list[dict]) -> ModelTurn:
        last = messages[-1]
        if last["role"] == "user":
            wanted = [k for k in CATALOG if k in last["content"].lower()] or ["backpack"]
            return ModelTurn("", "tool_calls", {"id": f"call_{uuid.uuid4().hex[:8]}", "name": "search_catalog",
                                                "arguments": {"items": wanted}})
        products = last["content"]
        total = sum(p["price"] for p in products)
        names = ", ".join(p["name"] for p in products)
        return ModelTurn(f"I'd pack: {names}. Total ${total:.2f}.", "stop")


def search_catalog(items: list[str]) -> list[dict]:
    return [{"sku": CATALOG[i][0], "name": CATALOG[i][1], "price": CATALOG[i][2]} for i in items if i in CATALOG]


TOOLS = {"search_catalog": search_catalog}


class GearAdvisor:
    def __init__(self, tracer_provider: TracerProvider, meter_provider: MeterProvider, model: FakeModel | None = None):
        self.tracer = tracer_provider.get_tracer("trailkart.gear_advisor")
        meter = meter_provider.get_meter("trailkart.gear_advisor")
        self.model = model or FakeModel()
        self.token_usage = meter.create_histogram(
            "gen_ai.client.token.usage", unit="{token}", description="Tokens used per model call")
        self.duration = meter.create_histogram(
            "gen_ai.client.operation.duration", unit="s", description="Model call duration")

    def _chat(self, messages: list[dict]) -> ModelTurn:
        base = {"gen_ai.operation.name": "chat", "gen_ai.provider.name": PROVIDER, "gen_ai.request.model": MODEL}
        with self.tracer.start_as_current_span(f"chat {MODEL}", kind=SpanKind.CLIENT, attributes=base) as span:
            started = time.perf_counter()
            turn = self.model.complete(messages)
            input_tokens = sum(count_tokens(str(m["content"])) for m in messages)
            output_tokens = count_tokens(turn.text) + (5 if turn.tool_call else 0)
            span.set_attribute("gen_ai.response.model", MODEL)
            span.set_attribute("gen_ai.response.id", turn.response_id)
            span.set_attribute("gen_ai.response.finish_reasons", [turn.finish_reason])
            span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
            span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
            self.token_usage.record(input_tokens, {**base, "gen_ai.token.type": "input"})
            self.token_usage.record(output_tokens, {**base, "gen_ai.token.type": "output"})
            self.duration.record(time.perf_counter() - started, base)
            return turn

    def _run_tool(self, call: dict):
        attrs = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": call["name"],
                 "gen_ai.tool.call.id": call["id"]}
        with self.tracer.start_as_current_span(f"execute_tool {call['name']}", kind=SpanKind.INTERNAL,
                                               attributes=attrs) as span:
            tool = TOOLS.get(call["name"])
            if tool is None:
                span.set_status(Status(StatusCode.ERROR, "unknown tool"))
                span.set_attribute("error.type", "UnknownTool")
                raise KeyError(call["name"])
            return tool(**call["arguments"])

    def ask(self, question: str, conversation_id: str | None = None, max_steps: int = 4) -> str:
        attrs = {
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": AGENT_NAME,
            "gen_ai.provider.name": PROVIDER,
            "gen_ai.request.model": MODEL,
            "gen_ai.conversation.id": conversation_id or uuid.uuid4().hex,
        }
        with self.tracer.start_as_current_span(f"invoke_agent {AGENT_NAME}", kind=SpanKind.INTERNAL,
                                               attributes=attrs) as span:
            messages = [{"role": "user", "content": question}]
            for _ in range(max_steps):
                turn = self._chat(messages)
                if turn.tool_call is None:
                    return turn.text
                result = self._run_tool(turn.tool_call)
                messages.append({"role": "tool", "content": result})
            span.set_status(Status(StatusCode.ERROR, "agent did not finish"))
            span.set_attribute("error.type", "MaxStepsExceeded")
            raise RuntimeError("agent exceeded max_steps")


if __name__ == "__main__":
    tp = TracerProvider()
    tp.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    question = " ".join(sys.argv[1:]) or "I need a tent and a stove for a weekend trip"
    print(GearAdvisor(tp, MeterProvider()).ask(question))
