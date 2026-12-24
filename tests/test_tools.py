from unittest import TestCase

from app.tools.market import create_research_tools
from app.tools.news import create_news_tools


class ToolAccessTests(TestCase):
    def test_research_tools(self):
        self.assertEqual(
            set(create_research_tools().functions),
            {
                "get_current_stock_price",
                "get_stock_fundamentals",
                "get_historical_stock_prices",
                "get_company_news",
            },
        )

    def test_news_only(self):
        self.assertEqual(set(create_news_tools().functions), {"get_company_news"})

def test_news_and_fundamental_timestamps(monkeypatch):
    from types import SimpleNamespace

    from app.tools import market

    stock = SimpleNamespace(
        info={"marketCap": 123, "regularMarketTime": 1700000000},
        news=[
            {"content": {"title": "One", "pubDate": "2025-01-01T15:00:00Z"}},
            {"title": "Two", "providerPublishTime": 1700000000},
            {"title": "Three"},
        ],
    )
    monkeypatch.setattr(market.yf, "Ticker", lambda symbol: stock)
    result = market.MarketResult.model_validate_json(
        create_news_tools().get_company_news("INFY.NS")
    )
    first, second, third = result.observations
    assert first.observed_at.year == 2025
    assert second.observed_at.timestamp() == 1700000000
    assert third.observed_at is None
    fundamentals = market.MarketResult.model_validate_json(
        create_research_tools().get_stock_fundamentals("INFY.NS")
    )
    assert fundamentals.observations[0].observed_at is None


def test_history_preserves_bar_times(monkeypatch):
    from unittest.mock import Mock

    import pandas as pd

    from app.tools import market

    stock = Mock()
    index = pd.date_range("2025-01-01", periods=3, tz="Asia/Kolkata")
    stock.history.return_value = pd.DataFrame({"Close": [10, None, 20]}, index=index)
    monkeypatch.setattr(market.yf, "Ticker", lambda symbol: stock)
    bars = market.MarketResult.model_validate_json(
        create_research_tools().get_historical_stock_prices("INFY.NS")
    )
    assert [row.observed_at for row in bars.observations] == [index[0], index[2]]
