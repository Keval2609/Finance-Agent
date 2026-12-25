"""HTTP adapter for the synchronous Agno research service."""

import asyncio

from fastapi import APIRouter, Request

from app import config, observability
from app.api.errors import ERRORS
from app.api.schemas import ErrorResponse, ResearchRequest, ResearchResponse
from app.providers.cloudflare import create_cloudflare_model
from app.providers.groq import create_groq_model
from app.services.research import ResearchError, ResearchTimeout, run_research

router = APIRouter()
REQUEST_TIMEOUT = 60


def _research(body: ResearchRequest):
    with observability.span("research_service") as attrs:
        report = _run(body)
        attrs["research.status"] = report.status
        attrs["tool_count"] = len(report.tools_used)
        attrs["warning_count"] = len(report.warnings)
        return report


def _run(body: ResearchRequest):
    factories = {"groq": create_groq_model, "cloudflare": create_cloudflare_model}
    try:
        model = factories[config.RESEARCH_PROVIDER]()
    except (KeyError, ValueError) as exc:
        raise ResearchError("Provider configuration failed.") from exc
    return run_research(body.question, model, ticker=body.ticker, require_evidence=True)


@router.post(
    "/v1/research",
    response_model=ResearchResponse,
    responses={code: {"model": ErrorResponse} for code, _, _ in ERRORS.values()},
)
async def research(body: ResearchRequest, request: Request):
    # One synchronous Agno run per worker in asyncio's bounded default executor.
    try:
        report = await asyncio.wait_for(asyncio.to_thread(_research, body), REQUEST_TIMEOUT)
        request.state.research_status = report.status
        return report
    except TimeoutError as exc:
        raise ResearchTimeout("Research deadline exceeded.") from exc
