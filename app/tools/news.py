"""Company news tools."""

from app.tools.market import MarketTools


def create_news_tools() -> MarketTools:
    return MarketTools(enable_stock_price=False, enable_company_news=True)
