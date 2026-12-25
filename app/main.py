"""Finance Agent ASGI application."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

from app import observability
from app.api.errors import ERRORS, error_response
from app.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    backend = observability.configure()
    app.state.tracing = backend
    try:
        yield
    finally:
        app.state.tracing = None
        if backend:
            try:
                await asyncio.wait_for(asyncio.to_thread(backend.close), timeout=3)
            except Exception:
                observability.log.warning("Could not finish tracing shutdown.")


app = FastAPI(title="Finance Agent", lifespan=lifespan)
app.add_middleware(observability.ResearchTracing)
for error_type in ERRORS:
    app.add_exception_handler(error_type, error_response)
app.include_router(router)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    # Starlette handles unexpected failures outside the request middleware.
    request_id = getattr(request.state, "request_id", None)
    headers = {"X-Request-ID": request_id} if request_id else {}
    return PlainTextResponse("Internal Server Error", status_code=500, headers=headers)


@app.get("/health")
async def health_check():
    return {"status": "ok"}
