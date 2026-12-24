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
