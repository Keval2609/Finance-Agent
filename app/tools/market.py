"""Read-only Yahoo Finance tools for stock research."""

from agno.tools.yfinance import YFinanceTools


def create_research_tools() -> YFinanceTools:
    return YFinanceTools(
        enable_stock_price=True,
        enable_stock_fundamentals=True,
        enable_historical_prices=True,
        enable_company_news=True,
    )
