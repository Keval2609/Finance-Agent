"""Build research and news agents for either model provider."""

from agno.agent import Agent
from agno.models.base import Model

from app.agents.prompts import NEWS_INSTRUCTIONS, RESEARCH_INSTRUCTIONS
from app.tools.market import create_research_tools
from app.tools.news import create_news_tools


def create_agent(model: Model, *, news: bool = False) -> Agent:
    return Agent(
        model=model,
        name="Financial News Agent" if news else None,
        tools=[create_news_tools() if news else create_research_tools()],
        instructions=list(NEWS_INSTRUCTIONS if news else RESEARCH_INSTRUCTIONS),
        add_datetime_to_context=news,
        markdown=True,
    )
