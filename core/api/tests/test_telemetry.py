"""OpenTelemetry: request, database and outgoing HTTP spans, trace ids in logs."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import app.core.telemetry as telemetry
import app.db.session as db_session
from app.config import get_settings
from app.core.logging import add_trace_ids
from app.main import create_application


def test_tracing_is_off_without_an_endpoint():
    assert get_settings().otel_exporter_otlp_endpoint is None
    assert telemetry.setup_tracing(create_application(), get_settings()) is False


def test_otlp_headers_are_parsed():
    assert telemetry.parse_headers("authorization=Bearer x=y, team = cms,broken") == {
        "authorization": "Bearer x=y", "team": "cms",
    }
    assert telemetry.parse_headers(None) == {}


@pytest.fixture
def traced(api, monkeypatch):
    """The API with tracing into memory instead of an OTLP endpoint."""
    _, headers = api
    exporter = InMemorySpanExporter()
    provider = telemetry.create_provider(get_settings(), exporter)
    monkeypatch.setattr(telemetry, "_provider", None)
    app = create_application()
    assert telemetry.setup_tracing(app, get_settings(), provider)
    telemetry.instrument_engine(db_session._engine)  # created by the api fixture
    yield TestClient(app), headers, provider, exporter
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    SQLAlchemyInstrumentor().uninstrument()
    HTTPXClientInstrumentor().uninstrument()


def spans(provider, exporter):
    provider.force_flush()
    return exporter.get_finished_spans()


def test_requests_and_queries_are_traced(traced):
    client, headers, provider, exporter = traced

    assert client.get("/api/content/post", headers=headers).status_code == 200
    # not traced; /health/live because /health itself queries the database now,
    # and those probe spans would not belong to the request's trace either
    assert client.get("/api/health/live").status_code == 200

    finished = spans(provider, exporter)
    [server] = [s for s in finished if s.kind.name == "SERVER"]
    assert server.name == "GET /api/content/{content_type}"
    assert server.attributes["http.status_code"] == 200
    assert server.resource.attributes["service.name"] == "mdhaps-api"
    dialect = db_session._engine.dialect.name  # sqlite or postgresql, whichever the tests run on
    queries = [s for s in finished if s.attributes.get("db.system") == dialect]
    assert queries, [s.name for s in finished]
    # the queries belong to the request's trace
    assert {q.context.trace_id for q in queries} == {server.context.trace_id}


def test_outgoing_http_calls_carry_the_trace(traced):
    _, _, provider, exporter = traced
    received = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            received["traceparent"] = self.headers.get("traceparent")
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.handle_request)
    thread.start()
    try:
        tracer = provider.get_tracer("test")
        with tracer.start_as_current_span("webhook") as span:
            httpx.get(f"http://127.0.0.1:{server.server_port}/hook")
            trace_id = format(span.get_span_context().trace_id, "032x")
            # log lines inside a span get its ids
            event = add_trace_ids(None, "info", {})
            assert event["trace_id"] == trace_id
    finally:
        thread.join(5)
        server.server_close()

    assert received["traceparent"].split("-")[1] == trace_id
    client_spans = [s for s in spans(provider, exporter) if s.kind.name == "CLIENT"]
    assert client_spans and client_spans[0].attributes["http.status_code"] == 204


def test_logs_outside_a_trace_have_no_ids():
    assert add_trace_ids(None, "info", {"event": "x"}) == {"event": "x"}
