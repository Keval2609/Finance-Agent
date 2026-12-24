"""Finance Agent ASGI application."""

from fastapi import FastAPI

from app.api.errors import ERRORS, error_response
from app.api.routes import router

app = FastAPI(title="Finance Agent")
for error_type in ERRORS:
    app.add_exception_handler(error_type, error_response)
app.include_router(router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}
