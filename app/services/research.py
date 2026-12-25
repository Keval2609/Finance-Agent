"""Research orchestration and report assembly."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from agno.models.base import Model
from agno.models.response import ToolExecution
from agno.run.agent import RunOutput
from agno.run.base import RunStatus
from pydantic import ValidationError

from app import config, observability
from app.agents.factory import create_agent
from app.services.price_range import format_levels, range_request
from app.tools.market import MarketResult, create_research_tools


@dataclass(frozen=True)
class DataTimestamp:
    ticker: str
    tool: str
    observed_at: datetime | None
    retrieved_at: datetime
    source: str = "Yahoo Finance"


@dataclass(frozen=True)
class ResearchReport:
    answer: str
    tools_used: tuple[str, ...]
    warnings: tuple[str, ...]
    status: Literal["ok", "insufficient_data"] = "ok"
    sources: tuple[str, ...] = ()
    data_timestamps: tuple[DataTimestamp, ...] = ()


class ResearchError(RuntimeError):
    """The agent could not produce a usable answer."""


class UnknownTicker(ResearchError):
    pass


class DataUnavailable(ResearchError):
    pass


class ResearchTimeout(ResearchError):
    pass


def _final_answer(result: RunOutput) -> str:
    # Agno accumulates assistant text across tool rounds in result.content.
    if result.messages:
        for message in reversed(result.messages):
            if message.role in {"tool", "user"} or message.tool_calls:
                break
            if message.role == "assistant" and isinstance(message.content, str):
                if text := message.content.strip():
                    return text
    elif isinstance(result.content, str) and result.content.strip():
        return result.content.strip()
    raise ResearchError("The agent returned no final text answer.")


def _report(
    answer: str, calls: list[ToolExecution], ticker: str | None, require_evidence: bool,
    missing_levels: list[str] | None = None,
) -> ResearchReport:
    timestamps = []
    warnings = []
    incomplete = False
    failures = {
        "unknown_ticker": UnknownTicker("The source did not recognize the ticker."),
        "data_unavailable": DataUnavailable("Market data is unavailable."),
        "timeout": ResearchTimeout("Market data request timed out."),
    }
    for call in calls:
        name = call.tool_name or "A tool"
        if call.tool_call_error:
            incomplete = True
            warnings.append(f"{name} failed. The answer may be incomplete.")
            continue
        if not call.result:
            incomplete = True
            if require_evidence:
                warnings.append(f"{name} returned no evidence.")
            continue
        try:
            result = MarketResult.model_validate_json(call.result)
        except ValidationError:
            incomplete = True
            warnings.append(f"{name} returned unusable evidence.")
            continue
        if result.error:
            raise failures[result.error]
        if not result.observations:
            incomplete = True
            warnings.append(f"{result.ticker} returned no data from {name}.")
        for row in result.observations:
            observed = row.observed_at
            if not observed:
                warnings.append(f"{result.ticker} has no observation time for {name}.")
            timestamps.append(DataTimestamp(
                result.ticker, name, observed, result.retrieved_at,
            ))

    if ticker and not any(item.ticker == ticker for item in timestamps):
        warnings.append(f"No evidence for {ticker}.")
        incomplete = True
    if missing_levels:
        warnings.extend(missing_levels)
        status = "insufficient_data"
    elif require_evidence and (incomplete or not timestamps):
        answer = "Insufficient data to answer the question."
        if not warnings:
            warnings.append("No supporting market data was returned.")
        status = "insufficient_data"
    else:
        status = "ok"

    return ResearchReport(
        answer=answer,
        tools_used=tuple(call.tool_name for call in calls if call.tool_name),
        warnings=tuple(dict.fromkeys(warnings)),
        status=status,
        sources=tuple(dict.fromkeys(item.source for item in timestamps)),
        data_timestamps=tuple(timestamps),
    )


def run_research(
    question: str, model: Model, *, news: bool = False,
    ticker: str | None = None, require_evidence: bool = False,
) -> ResearchReport:
    """Run one question without printing or reading interactive input."""
    question = question.strip()
    if not question:
        raise ValueError("Enter a question, including a ticker such as AAPL.")
    if ticker:
        ticker = ticker.strip().upper()
        if not news and (request := range_request(question, ticker)):
            with observability.span("price_range_lookup") as attrs:
                attrs["research.mode"] = "price_range"
                raw = create_research_tools().get_stock_fundamentals(ticker)
            result = MarketResult.model_validate_json(raw)
            data = result.observations[0].model_dump() if result.observations else {}
            if request.matches_company(data):
                answer, missing = format_levels(ticker, request.levels, data)
                call = ToolExecution(
                    tool_name="get_stock_fundamentals", tool_args={"symbol": ticker}, result=raw,
                )
                return _report(answer, [call], ticker, require_evidence, missing)
            # An explicit company conflicts with the ticker. Ask the agent to clarify.
            question += "\nThe company and ticker may conflict. Ask for clarification."
        question = f"{question}\nTicker: {ticker}"

    agent = create_agent(model, news=news)
    try:
        with observability.span("agent_research") as attrs:
            attrs["research.mode"] = "agent"
            attrs["provider"] = config.RESEARCH_PROVIDER
            result = agent.run(question, stream=False)
    except Exception as exc:
        if isinstance(exc, TimeoutError) or getattr(exc, "status_code", None) in (408, 504):
            raise ResearchTimeout("Provider timed out.") from exc
        raise ResearchError("Provider request failed.") from exc
    if result.status != RunStatus.completed:
        raise ResearchError(f"Research did not complete ({result.status.value}).")
    return _report(_final_answer(result), result.tools or [], ticker, require_evidence)
