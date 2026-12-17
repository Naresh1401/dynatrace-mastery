"""OpenTelemetry setup shared by the three TrailKart services.

Every service gets its *own* tracer, meter and logger provider (not the global
ones). That keeps `service.name` correct even when the tests run all three
services inside one Python process, and it makes the wiring explicit, which is
the point of a teaching lab.

How data leaves the process:

* tests          -> in-memory exporters passed in by tests/conftest.py
* local / Docker -> OTLP over HTTP to an OpenTelemetry Collector, configured by
                    the standard OTEL_EXPORTER_OTLP_* environment variables
* quick look     -> TRAILKART_CONSOLE=1 prints spans and metrics to stdout

Dynatrace-specific rule baked in here (Module 07): the Dynatrace OTLP metrics
endpoint works only with DELTA temporality for counters and histograms, so the
metric exporter asks for delta explicitly instead of relying on the SDK default
(cumulative).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.logs import SeverityNumber
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import (
    BatchLogRecordProcessor,
    LogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.metrics import (
    Counter,
    Histogram,
    MeterProvider,
    ObservableCounter,
    ObservableGauge,
    ObservableUpDownCounter,
    UpDownCounter,
)
from opentelemetry.sdk.metrics.export import (
    AggregationTemporality,
    ConsoleMetricExporter,
    MetricReader,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)

# Counters and histograms as DELTA; up-down counters and gauges stay CUMULATIVE
# (Dynatrace maps a cumulative UpDownCounter to a gauge, which is what you want
# for "items currently in stock"-style values). This is the same split the SDK
# applies for OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta.
DELTA_TEMPORALITY: dict[type, AggregationTemporality] = {
    Counter: AggregationTemporality.DELTA,
    Histogram: AggregationTemporality.DELTA,
    ObservableCounter: AggregationTemporality.DELTA,
    UpDownCounter: AggregationTemporality.CUMULATIVE,
    ObservableUpDownCounter: AggregationTemporality.CUMULATIVE,
    ObservableGauge: AggregationTemporality.CUMULATIVE,
}

_SEVERITY = {
    logging.DEBUG: SeverityNumber.DEBUG,
    logging.INFO: SeverityNumber.INFO,
    logging.WARNING: SeverityNumber.WARN,
    logging.ERROR: SeverityNumber.ERROR,
    logging.CRITICAL: SeverityNumber.FATAL,
}


@dataclass
class Telemetry:
    """Everything a service needs to emit traces, metrics and logs."""

    service_name: str
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    logger_provider: LoggerProvider
    log: logging.Logger

    @property
    def tracer(self) -> trace.Tracer:
        return self.tracer_provider.get_tracer(f"trailkart.{self.service_name}")

    @property
    def meter(self):
        return self.meter_provider.get_meter(f"trailkart.{self.service_name}")

    def shutdown(self) -> None:
        self.tracer_provider.shutdown()
        self.meter_provider.shutdown()
        self.logger_provider.shutdown()


class OTelLogHandler(logging.Handler):
    """Bridges Python `logging` records into OpenTelemetry log records.

    The record is emitted inside the *current* OTel context, so it carries the
    active trace_id and span_id. That is what lets Dynatrace show "logs for
    this trace" (and "trace for this log") without any parsing.
    """

    def __init__(self, logger_provider: LoggerProvider, scope: str):
        super().__init__()
        self._logger = logger_provider.get_logger(scope)

    def emit(self, record: logging.LogRecord) -> None:
        attributes = {
            "code.function.name": record.funcName,
            "code.line.number": record.lineno,
        }
        attributes.update(getattr(record, "otel_attributes", {}) or {})
        self._logger.emit(
            timestamp=int(record.created * 1e9),
            context=otel_context.get_current(),
            severity_number=_SEVERITY.get(record.levelno, SeverityNumber.INFO),
            severity_text=record.levelname,
            body=record.getMessage(),
            attributes=attributes,
        )


class JsonConsoleFormatter(logging.Formatter):
    """One JSON object per line, using the field names Dynatrace expects for logs.

    `content`, `loglevel`, `trace_id` and `span_id` are the Semantic Dictionary
    names (Module 08), so a log shipper that reads stdout (OneAgent, the
    Collector filelog receiver, Fluent Bit) produces records you can join to
    traces straight away.
    """

    def __init__(self, service_name: str):
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        span_ctx = trace.get_current_span().get_span_context()
        doc = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "loglevel": record.levelname,
            "service.name": self.service_name,
            "content": record.getMessage(),
        }
        if span_ctx.is_valid:
            doc["trace_id"] = format(span_ctx.trace_id, "032x")
            doc["span_id"] = format(span_ctx.span_id, "016x")
        doc.update(getattr(record, "otel_attributes", {}) or {})
        return json.dumps(doc)


def build_telemetry(
    service_name: str,
    *,
    span_exporter: SpanExporter | None = None,
    metric_reader: MetricReader | None = None,
    log_exporter: LogRecordExporter | None = None,
    resource_attributes: dict | None = None,
) -> Telemetry:
    """Create providers for one service.

    Pass exporters explicitly (tests) or leave them as None to pick them from
    the environment (see module docstring).
    """
    attrs = {
        "service.name": service_name,
        "service.namespace": "trailkart",
        "service.version": os.getenv("TRAILKART_VERSION", "1.0.0"),
        "deployment.environment.name": os.getenv("TRAILKART_ENV", "local"),
    }
    attrs.update(resource_attributes or {})
    # Resource.create() also merges OTEL_RESOURCE_ATTRIBUTES from the environment.
    resource = Resource.create(attrs)

    sync = span_exporter is not None  # tests want spans immediately, not batched
    otlp = bool(os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"))
    console = os.getenv("TRAILKART_CONSOLE") == "1"

    # --- traces -------------------------------------------------------------
    tracer_provider = TracerProvider(resource=resource)
    if span_exporter is None and otlp:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        span_exporter = OTLPSpanExporter()
    elif span_exporter is None and console:
        span_exporter = ConsoleSpanExporter()
    if span_exporter is not None:
        processor = SimpleSpanProcessor(span_exporter) if sync else BatchSpanProcessor(span_exporter)
        tracer_provider.add_span_processor(processor)

    # --- metrics ------------------------------------------------------------
    readers: list[MetricReader] = []
    if metric_reader is not None:
        readers.append(metric_reader)
    elif otlp:
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter

        readers.append(
            PeriodicExportingMetricReader(
                OTLPMetricExporter(preferred_temporality=DELTA_TEMPORALITY),
                export_interval_millis=int(os.getenv("OTEL_METRIC_EXPORT_INTERVAL", "10000")),
            )
        )
    elif console:
        readers.append(
            PeriodicExportingMetricReader(
                ConsoleMetricExporter(preferred_temporality=DELTA_TEMPORALITY),
                export_interval_millis=10000,
            )
        )
    meter_provider = MeterProvider(resource=resource, metric_readers=readers)

    # --- logs ---------------------------------------------------------------
    logger_provider = LoggerProvider(resource=resource)
    if log_exporter is None and otlp:
        from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter

        log_exporter = OTLPLogExporter()
    if log_exporter is not None:
        processor = (
            SimpleLogRecordProcessor(log_exporter) if sync else BatchLogRecordProcessor(log_exporter)
        )
        logger_provider.add_log_record_processor(processor)

    log = logging.getLogger(f"trailkart.{service_name}")
    log.setLevel(logging.INFO)
    log.propagate = False
    log.handlers.clear()
    log.addHandler(OTelLogHandler(logger_provider, f"trailkart.{service_name}"))
    if not sync:  # humans running the lab also want to see logs on stdout
        stream = logging.StreamHandler(sys.stdout)
        stream.setFormatter(JsonConsoleFormatter(service_name))
        log.addHandler(stream)

    return Telemetry(service_name, tracer_provider, meter_provider, logger_provider, log)
