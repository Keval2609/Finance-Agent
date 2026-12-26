"""HTTP boundary for the standalone UI. Never import provider configuration here."""

import os
from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError


class Observation(BaseModel):
    ticker: str
    tool: str
    source: str
    observed_at: datetime | None
    retrieved_at: datetime


class Report(BaseModel):
    status: Literal["ok", "insufficient_data"]
    answer: str = Field(min_length=1)
    sources: list[str]
    data_timestamps: list[Observation]
    warnings: list[str]


class ResearchFailure(Exception):
    def __init__(self, message: str, request_id: str = ""):
        super().__init__(message)
        self.request_id = request_id


TIMEOUT = "Research took too long. Try a more specific question or run it again."
UNEXPECTED = "The research service returned an unexpected response."
ERRORS = {
    422: "Check the research question and ticker.",
    404: "The ticker was not recognized. Check the symbol and exchange suffix.",
    503: "Market data is temporarily unavailable. Try again later.",
    502: "The research provider could not complete this request.",
    504: TIMEOUT,
}


def endpoint(path: str) -> str:
    return os.getenv("FINANCE_API_URL", "http://127.0.0.1:8000").rstrip("/") + path


def available() -> bool:
    try:
        return httpx.get(endpoint("/health"), timeout=3).is_success
    except (httpx.HTTPError, httpx.InvalidURL):
        return False


def research(question: str, ticker: str) -> tuple[Report, str]:
    payload = {"question": question}
    if ticker:
        payload["ticker"] = ticker
    try:
        response = httpx.post(
            endpoint("/v1/research"), json=payload, timeout=httpx.Timeout(70, connect=5)
        )
    except httpx.TimeoutException:
        raise ResearchFailure(TIMEOUT) from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise ResearchFailure(
            "Cannot connect to the research service. Check that the API is running."
        ) from None

    request_id = response.headers.get("X-Request-ID", "")
    if response.status_code != 200:
        raise ResearchFailure(ERRORS.get(response.status_code, UNEXPECTED), request_id)
    try:
        return Report.model_validate_json(response.content), request_id
    except ValidationError:
        raise ResearchFailure(UNEXPECTED, request_id) from None
