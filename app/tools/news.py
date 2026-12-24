"""Company news tools."""

from agno.tools.yfinance import YFinanceTools


def create_news_tools() -> YFinanceTools:
    # Agno enables stock prices by default.
    return YFinanceTools(enable_stock_price=False, enable_company_news=True)
