"""Public failures contain no request bodies or provider exception text."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.schemas import ErrorResponse
from app.services.research import DataUnavailable, ResearchError, ResearchTimeout, UnknownTicker


ERRORS = {
    RequestValidationError: (422, "invalid_input", "Check the question and optional ticker."),
    UnknownTicker: (404, "unknown_ticker", "The market source did not recognize the ticker."),
    DataUnavailable: (503, "data_unavailable", "Market data is temporarily unavailable."),
    ResearchTimeout: (504, "timeout", "The research request timed out."),
    ResearchError: (502, "provider_error", "The model provider could not complete the request."),
}


async def error_response(request: Request, exc: Exception) -> JSONResponse:
    code, status, message = ERRORS.get(type(exc), ERRORS[ResearchError])
    body = ErrorResponse(status=status, message=message)
    return JSONResponse(status_code=code, content=body.model_dump())
