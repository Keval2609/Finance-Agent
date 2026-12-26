"""Optional, request-local tracing. Never pass application payloads to the SDK."""

import logging
import os
import sys
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import perf_counter
from typing import Callable
from uuid import uuid4

from starlette.datastructures import MutableHeaders

from app import config

log = logging.getLogger(__name__)
_REQUEST = "POST /v1/research"
_ERRORS = {
    422: "invalid_input", 404: "unknown_ticker", 503: "data_unavailable",
    502: "provider_error", 504: "timeout", 500: "internal_error",
}
_ALLOWED = {
    "http.method": {"POST"},
    "http.route": {"/v1/research"},
    "http.status_code": {200, *_ERRORS},
    "research.status": {"ok", "insufficient_data", *_ERRORS.values()},
    "research.mode": {"agent", "price_range"},
    "provider": {"groq", "cloudflare"},
    "error.category": set(_ERRORS.values()),
}


@dataclass(frozen=True)
class Backend:
    start: Callable
    close: Callable


def local_backend(exporter=None) -> Backend:
    """Use an isolated provider with no environment-discovered resource fields."""
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

    provider = TracerProvider(resource=Resource({"service.name": "finance-agent"}),
                              shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter or ConsoleSpanExporter(out=sys.stdout)))
    tracer = provider.get_tracer("finance-agent")

    def start(name):
        return tracer.start_as_current_span(name, record_exception=False, set_status_on_exception=False)

    return Backend(start, provider.shutdown)


def configure() -> Backend | None:
    mode = config.LOGFIRE_MODE
    if mode == "off":
        return None
    if mode == "hosted" and os.getenv("CI", "").lower() in {"true", "1"}:
        log.warning("Hosted tracing disabled in CI.")
        return None
    try:
        if mode == "local":
            return local_backend()
        if mode == "hosted":
            import logfire

            sdk = logfire.configure(
                local=True, service_name="finance-agent", token=config.LOGFIRE_TOKEN or None,
                send_to_logfire=True, console=False, inspect_arguments=False,
                metrics=False, distributed_tracing=False,
            )
            return Backend(sdk.span, lambda: sdk.shutdown(timeout_millis=2000))
    except Exception:
        pass
    log.warning("Tracing disabled. Check the optional packages, mode and hosted credentials.")
    return None


# asyncio.to_thread copies the current context, including the active parent span.
_active: ContextVar[tuple[Backend, str] | None] = ContextVar("research_trace", default=None)


@contextmanager
def span(name: str):
    attributes = {}
    active = _active.get()
    if active is None:
        yield attributes
        return

    backend, request_id = active
    stack = ExitStack()
    started = perf_counter()
    try:
        current = stack.enter_context(backend.start(name))
    except Exception:
        log.warning("Could not start a research trace.")
        yield attributes
        return
    try:
        yield attributes
    finally:
        # Close with no exception information, even when upstream code fails.
        try:
            current.set_attribute("request_id", request_id)
            current.set_attribute("duration_ms", round((perf_counter() - started) * 1000, 3))
            for key, value in attributes.items():
                if key in _ALLOWED and value in _ALLOWED[key]:
                    current.set_attribute(key, value)
                elif key in {"tool_count", "warning_count"} and type(value) is int and value >= 0:
                    current.set_attribute(key, value)
        except Exception:
            log.warning("Could not annotate a research trace.")
        try:
            stack.close()
        except Exception:
            log.warning("Could not finish a research trace.")


class ResearchTracing:
    """Wrap validation and error handling without inspecting bodies or incoming headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "POST"
                or scope["path"] != "/v1/research"):
            return await self.app(scope, receive, send)

        request_id = uuid4().hex
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        backend = getattr(scope["app"].state, "tracing", None)
        token = _active.set((backend, request_id) if backend else None)
        status = 500

        async def send_response(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            with span(_REQUEST) as attrs:
                try:
                    await self.app(scope, receive, send_response)
                finally:
                    attrs["http.method"] = "POST"
                    attrs["http.route"] = "/v1/research"
                    attrs["http.status_code"] = status
                    if status in _ERRORS:
                        attrs["error.category"] = attrs["research.status"] = _ERRORS[status]
                    elif status == 200:
                        attrs["research.status"] = state.get("research_status")
        finally:
            _active.reset(token)
