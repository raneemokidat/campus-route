"""OpenTelemetry tracing setup for the agent.

Only safe metadata is attached to spans. Message text, prompts and answers are
never attributes, so PII cannot leak through traces.
"""

import atexit
import os
from threading import Lock

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor

SERVICE_VERSION = "2.0.0"
_lock = Lock()
_provider: TracerProvider | None = None


def configure_tracing() -> None:
    """Configure one process-wide provider; OTLP export is opt-in via environment."""
    global _provider
    if _provider is not None:
        return

    with _lock:
        if _provider is not None:
            return
        provider = TracerProvider(
            resource=Resource.create({SERVICE_NAME: "campus-route-agent", "service.version": SERVICE_VERSION})
        )
        traces_endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
        base_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
        if traces_endpoint:
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=traces_endpoint)))
        elif base_endpoint:
            provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{base_endpoint.rstrip('/')}/v1/traces"))
            )
        elif os.getenv("OTEL_TRACES_CONSOLE", "").lower() == "true":
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

        trace.set_tracer_provider(provider)
        _provider = provider
        atexit.register(provider.shutdown)


def get_tracer():
    """Return this service's named tracer (no-op until an SDK provider is configured)."""
    return trace.get_tracer("campus-route.agent", SERVICE_VERSION)
