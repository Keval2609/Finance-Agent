"""Company news briefings for either model provider."""

from agno.agent import Agent
from agno.tools.yfinance import YFinanceTools

from app.agents.prompts import NEWS_INSTRUCTIONS


def create_news_agent(model):
    return Agent(
        name="Financial News Agent",
        model=model,
        tools=[YFinanceTools(enable_stock_price=False, enable_company_news=True)],
        add_datetime_to_context=True,
        instructions=list(NEWS_INSTRUCTIONS),
        markdown=True,
    )
