"""Exercise local tracing without real provider calls or external telemetry."""

import asyncio
import json
import sys
from threading import Event
from unittest.mock import Mock
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from yfinance.exceptions import YFPricesMissingError

from app import config, observability
from app.api import routes
from app.main import app

URL = "/v1/research"
BODY = {"question": "INFY.NS private-question"}
ROOT = "POST /v1/research"
pytestmark = pytest.mark.anyio


@pytest.fixture
async def traces(monkeypatch):
    memory = pytest.importorskip("opentelemetry.sdk.trace.export.in_memory_span_exporter")
    exporter = memory.InMemorySpanExporter()
    monkeypatch.setattr(observability, "configure", lambda: observability.local_backend(exporter))
    async with app.router.lifespan_context(app):
        yield exporter.get_finished_spans


def by_name(spans):
    return {span.name: span for span in spans}


def assert_private(spans):
    raw = json.dumps([span.to_json() for span in spans])
    for secret in ("private-", "INFY.NS", "TCS.NS", "fake-key", "1500 INR", "999 INR"):
        assert secret not in raw
    assert all(not span.events for span in spans)


async def test_disabled_and_untrusted_request_id(client, quotes, monkeypatch):
    monkeypatch.setattr(config, "LOGFIRE_TOKEN", "private-token")
    monkeypatch.setattr(observability, "local_backend", lambda: pytest.fail("tracing enabled"))
    async with app.router.lifespan_context(app):
        assert app.state.tracing is None
        response = await client.post(URL, json=BODY, headers={"X-Request-ID": "private-id"})
        assert UUID(response.headers["X-Request-ID"]).version == 4
        assert "request_id" not in response.json()


@pytest.mark.parametrize("mode,token", [
    ("hosted", ""), ("hosted", "private-token"), ("invalid", ""), ("local", ""),
])
async def test_configuration_fallback(client, quotes, monkeypatch, mode, token, caplog):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(config, "LOGFIRE_MODE", mode)
    monkeypatch.setattr(config, "LOGFIRE_TOKEN", token)
    monkeypatch.setitem(sys.modules, "logfire", None)
    monkeypatch.setitem(sys.modules, "opentelemetry.sdk.trace", None)
    async with app.router.lifespan_context(app):
        assert app.state.tracing is None
        assert (await client.post(URL, json=BODY)).status_code == 200
    assert "Tracing disabled" in caplog.text
    assert "private-token" not in caplog.text


async def test_hosted_requires_explicit_opt_in(monkeypatch):
    logfire = Mock()
    monkeypatch.setitem(sys.modules, "logfire", logfire)
    monkeypatch.setattr(config, "LOGFIRE_TOKEN", "private-token")
    assert observability.configure() is None
    logfire.configure.assert_not_called()
    monkeypatch.setattr(config, "LOGFIRE_MODE", "hosted")
    monkeypatch.setenv("CI", "true")
    assert observability.configure() is None
    logfire.configure.assert_not_called()
    monkeypatch.delenv("CI")
    async with app.router.lifespan_context(app):
        logfire.configure.assert_called_once()
        options = logfire.configure.call_args.kwargs
        assert options["send_to_logfire"] and options["local"]
        assert not options["inspect_arguments"] and not options["metrics"]
    logfire.configure.return_value.shutdown.assert_called_once_with(timeout_millis=2000)


async def test_local_console_and_repeated_lifespan(client, quotes, monkeypatch, capsys):
    pytest.importorskip("opentelemetry.sdk.trace")
    monkeypatch.setattr(config, "LOGFIRE_MODE", "local")
    monkeypatch.setattr(config, "LOGFIRE_TOKEN", "private-token")
    monkeypatch.setitem(sys.modules, "logfire", None)
    for _ in range(2):
        async with app.router.lifespan_context(app):
            response = await client.post(URL, json=BODY)
        output = capsys.readouterr().out
        assert output.count(ROOT) == 1
        assert response.headers["X-Request-ID"] in output
        assert "private-" not in output and "INFY.NS" not in output
        assert app.state.tracing is None


@pytest.mark.parametrize("question,leaf", [
    ("private-question", "agent_research"), ("52w high", "price_range_lookup"),
])
async def test_linked_spans(client, quotes, traces, question, leaf):
    quotes["INFY.NS"]["fiftyTwoWeekHigh"] = 1728
    quotes["INFY.NS"]["longName"] = "private-company"
    result = await client.post(URL + "?q=private-query", json={"ticker": "INFY.NS", "question": question},
                               headers={"authorization": "private-token", "X-Request-ID": "private-id"})
    spans = traces()
    assert len(spans) == 3
    named = by_name(spans)
    root, service, operation = named[ROOT], named["research_service"], named[leaf]
    assert root.parent is None
    assert service.parent.span_id == root.context.span_id
    assert operation.parent.span_id == service.context.span_id
    assert len({s.context.trace_id for s in spans}) == 1
    assert {s.attributes["request_id"] for s in spans} == {result.headers["X-Request-ID"]}
    assert all(s.attributes["duration_ms"] >= 0 for s in spans)
    assert root.attributes["research.status"] == "ok"
    assert service.attributes["tool_count"] == 1
    assert service.attributes["warning_count"] == len(result.json()["warnings"])
    if leaf == "agent_research":
        assert operation.attributes["provider"] == "groq"
    else:
        assert "provider" not in operation.attributes
    assert_private(spans)


async def test_validation_and_excluded_routes(client, traces):
    for path in ("/health", "/docs", "/openapi.json"):
        response = await client.get(path)
        assert "X-Request-ID" not in response.headers
    assert not traces()
    response = await client.post(URL, json={**BODY, "ticker": "private-invalid!"})
    root, = traces()
    assert root.attributes["http.status_code"] == 422
    assert root.attributes["request_id"] == response.headers["X-Request-ID"]
    assert root.attributes["error.category"] == "invalid_input"
    assert_private(traces())


@pytest.mark.parametrize("error,status,category", [
    ({}, 200, "insufficient_data"),
    (YFPricesMissingError("INFY.NS", "", yahoo_reason="Symbol not found"), 404, "unknown_ticker"),
    (ConnectionError("private-error"), 503, "data_unavailable"),
    (TimeoutError("private-error"), 504, "timeout"),
])
async def test_market_outcomes(client, quotes, traces, error, status, category):
    quotes["INFY.NS"] = error
    response = await client.post(URL, json=BODY)
    root = by_name(traces())[ROOT]
    assert response.status_code == root.attributes["http.status_code"] == status
    assert root.attributes["research.status"] == category
    assert_private(traces())


async def test_provider_failure(client, monkeypatch, traces):
    from agno.agent import Agent

    monkeypatch.setattr(Agent, "run", Mock(side_effect=RuntimeError("private-provider")))
    assert (await client.post(URL, json=BODY)).status_code == 502
    assert by_name(traces())[ROOT].attributes["error.category"] == "provider_error"
    assert_private(traces())


async def test_unexpected_error(monkeypatch, traces):
    monkeypatch.setattr(routes, "_run", Mock(side_effect=RuntimeError("private-failure")))
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                           base_url="http://test") as client:
        response = await client.post(URL, json=BODY)
    assert response.status_code == 500
    attrs = by_name(traces())[ROOT].attributes
    assert attrs["error.category"] == "internal_error"
    assert attrs["request_id"] == response.headers["X-Request-ID"]
    assert_private(traces())


async def test_worker_outlives_request(client, quotes, traces, monkeypatch):
    release = Event()
    started = Event()

    def wait():
        started.set()
        release.wait(5)
        return {}

    quotes["INFY.NS"] = wait
    monkeypatch.setattr(routes, "REQUEST_TIMEOUT", 0.3)
    try:
        slow = asyncio.create_task(client.post(URL, json=BODY))
        assert await asyncio.to_thread(started.wait, 2)
        fast = await client.post(URL, json={"question": "TCS.NS"})
        timed_out = await slow
        assert fast.status_code == 200 and timed_out.status_code == 504
        slow_id = timed_out.headers["X-Request-ID"]
        fast_id = fast.headers["X-Request-ID"]
        assert slow_id != fast_id
        root, = [s for s in traces() if s.attributes["request_id"] == slow_id]
        assert root.attributes["error.category"] == "timeout"
    finally:
        release.set()
    async with asyncio.timeout(3):
        while len(traces()) < 6:
            await asyncio.sleep(0.01)
    assert len(traces()) == 6
    assert all((s.context.trace_id == root.context.trace_id) ==
               (s.attributes["request_id"] == slow_id) for s in traces())
    assert_private(traces())


async def test_export_failure_preserves_response(client, quotes, monkeypatch):
    from app.services.research import ResearchReport

    response = ResearchReport("private-answer", (), ())
    monkeypatch.setattr(routes, "_run", lambda body: response)
    baseline = await client.post(URL, json=BODY)
    exporter = Mock()
    exporter.export.side_effect = RuntimeError("export failed")
    pytest.importorskip("opentelemetry.sdk.trace")
    monkeypatch.setattr(observability, "configure", lambda: observability.local_backend(exporter))
    async with app.router.lifespan_context(app):
        observed = await client.post(URL, json=BODY)
    assert exporter.export.called
    assert observed.status_code == baseline.status_code == 200
    assert observed.json() == baseline.json()


async def test_base_install_without_tracing_packages():
    import subprocess

    script = """
import sys
sys.modules['opentelemetry'] = None
sys.modules['logfire'] = None
from app.main import app
from app import observability
from cli import main
assert observability.configure() is None
assert '/v1/research' in app.openapi()['paths']
main(['--help'])
"""
    subprocess.run([sys.executable, "-c", script], check=True, capture_output=True, timeout=60)
