"""Validated request and response bodies for the research API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.research import DataTimestamp


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1)
    ticker: str | None = Field(
        default=None, max_length=32,
        pattern=r"^\^?[A-Za-z0-9]+(?:[.=&-][A-Za-z0-9]+)*$",
    )

    @field_validator("ticker")
    @classmethod
    def normalize_symbol(cls, value: str | None) -> str | None:
        return value.upper() if value else None


class ResearchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["ok", "insufficient_data"]
    answer: str
    sources: list[str]
    data_timestamps: list[DataTimestamp]
    warnings: list[str]


class ErrorResponse(BaseModel):
    status: Literal["invalid_input", "unknown_ticker", "data_unavailable", "provider_error", "timeout"]
    message: str
