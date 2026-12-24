"""Research orchestration and report assembly."""

from dataclasses import dataclass

from agno.models.base import Model
from agno.run.base import RunStatus

from app.agents.factory import create_agent


@dataclass(frozen=True)
class ResearchReport:
    answer: str
    tools_used: tuple[str, ...]
    warnings: tuple[str, ...]


class ResearchError(RuntimeError):
    """The agent could not produce a usable answer."""


def run_research(question: str, model: Model, *, news: bool = False) -> ResearchReport:
    """Run one question without printing or reading interactive input."""
    question = question.strip()
    if not question:
        raise ValueError("Enter a question, including a ticker such as AAPL.")

    agent = create_agent(model, news=news)
    result = agent.run(question, stream=False)
    if result.status != RunStatus.completed:
        raise ResearchError(f"Research did not complete ({result.status.value}).")
    if not isinstance(result.content, str) or not result.content.strip():
        raise ResearchError("The agent returned no text answer.")

    calls = result.tools or []
    return ResearchReport(
        answer=result.content.strip(),
        tools_used=tuple(call.tool_name for call in calls if call.tool_name),
        warnings=tuple(
            f"{call.tool_name or 'A tool'} failed. The answer may be incomplete."
            for call in calls
            if call.tool_call_error
        ),
    )
