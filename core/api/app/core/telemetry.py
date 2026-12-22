"""OpenTelemetry tracing for the API.

On when OTEL_EXPORTER_OTLP_ENDPOINT is set (OTLP over HTTP: a Collector, Jaeger,
Grafana Tempo, …). Traced: every request (FastAPI), every database query
(SQLAlchemy) and every outgoing HTTP call (httpx: webhooks, the plugin host,
theme revalidation — these also carry the traceparent header). Log lines
written inside a trace get its trace_id and span_id.
"""

from typing import Any

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

from app import __version__
from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Requests that would only add noise
EXCLUDED_URLS = "api/health"

_provider: TracerProvider | None = None


def parse_headers(value: str | None) -> dict[str, str]:
    """OTEL_EXPORTER_OTLP_HEADERS format: "key=value,key2=value2"."""
    headers = {}
    for item in (value or "").split(","):
        key, sep, val = item.partition("=")
        if sep and key.strip():
            headers[key.strip()] = val.strip()
    return headers


def create_provider(settings: Settings, exporter: SpanExporter | None = None) -> TracerProvider:
    resource = Resource.create({
        "service.name": settings.otel_service_name,
        "service.version": __version__,
        "deployment.environment": settings.environment,
    })
    provider = TracerProvider(
        resource=resource,
        sampler=ParentBased(TraceIdRatioBased(settings.otel_traces_sampler_ratio)),
    )
    if exporter is None:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        exporter = OTLPSpanExporter(
            endpoint=settings.otel_exporter_otlp_endpoint.rstrip("/") + "/v1/traces",
            headers=parse_headers(settings.otel_exporter_otlp_headers),
        )
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider


def setup_tracing(app: FastAPI, settings: Settings, provider: TracerProvider | None = None) -> bool:
    """Instrument the app; False (and nothing done) when tracing is not configured."""
    global _provider
    if provider is None:
        if not settings.otel_exporter_otlp_endpoint:
            return False
        provider = create_provider(settings)

    _provider = provider
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider, excluded_urls=EXCLUDED_URLS)
    # patches httpx for the whole process; again with the new provider if set up before
    httpx_instrumentor = HTTPXClientInstrumentor()
    if httpx_instrumentor.is_instrumented_by_opentelemetry:
        httpx_instrumentor.uninstrument()
    httpx_instrumentor.instrument(tracer_provider=provider)
    logger.info("Tracing enabled", endpoint=settings.otel_exporter_otlp_endpoint,
                service=settings.otel_service_name)
    return True


def instrument_engine(engine: Any) -> None:
    """Trace the queries of a database engine created after setup_tracing."""
    if _provider is not None:
        SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine, tracer_provider=_provider)


def shutdown_tracing() -> None:
    """Send the spans still in the batch."""
    if _provider is not None:
        _provider.force_flush()
