"""Read-only Yahoo Finance tools with structured, timestamped results."""

from datetime import UTC, datetime
from math import isfinite
from typing import Literal

import yfinance as yf
from agno.tools.yfinance import YFinanceTools
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from yfinance.exceptions import YFTickerMissingError


class Observation(BaseModel):
    # Quotes, news and historical bars have different payloads.
    model_config = ConfigDict(extra="allow")
    observed_at: AwareDatetime | None


class MarketResult(BaseModel):
    ticker: str
    retrieved_at: AwareDatetime
    observations: list[Observation] = Field(default_factory=list)
    error: Literal["unknown_ticker", "data_unavailable", "timeout"] | None = None


def _time(value):
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, UTC)
        parsed = datetime.fromisoformat(str(value))
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def _fetch(symbol, read):
    ticker = symbol.strip().upper()
    try:
        rows = read(yf.Ticker(ticker))
        return MarketResult(ticker=ticker, retrieved_at=datetime.now(UTC), observations=rows).model_dump_json()
    except YFTickerMissingError as exc:
        # A missing timezone or a possibly delisted symbol is not confirmation.
        reason = getattr(exc, "yahoo_reason", None)
        error = "unknown_ticker" if reason in {"Symbol not found", "Invalid symbol"} else None
    except TimeoutError:
        error = "timeout"
    except Exception as exc:
        # Never send upstream exception text to the model.
        code = getattr(getattr(exc, "response", None), "status_code", None)
        timed_out = code in (408, 504) or getattr(exc, "code", None) == 28
        error = "timeout" if timed_out else "data_unavailable"
    return MarketResult(ticker=ticker, retrieved_at=datetime.now(UTC), error=error).model_dump_json()


def _quote(stock):
    info = stock.info or {}
    price = info.get("regularMarketPrice")
    observed = _time(info.get("regularMarketTime"))
    if price is None:
        price = info.get("currentPrice")
        observed = None
    if not isinstance(price, (float, int)) or not isfinite(price):
        return []
    return [{"price": price, "currency": info.get("currency"),
             "observed_at": observed}]


def _fundamentals(stock):
    info = stock.info or {}
    fields = ("longName", "shortName", "sector", "industry", "marketCap", "forwardPE",
              "priceToBook", "dividendYield", "trailingEps", "beta",
              "fiftyTwoWeekHigh", "fiftyTwoWeekLow")
    data = {key: info[key] for key in fields if info.get(key) is not None}
    return [dict(data, currency=info.get("currency"), observed_at=None)] if data else []


class MarketTools(YFinanceTools):
    def get_current_stock_price(self, symbol: str) -> str:
        """Get the latest available price, currency and quote time for a ticker."""
        return _fetch(symbol, _quote)

    def get_stock_fundamentals(self, symbol: str) -> str:
        """Get 52-week high and low, currency, company name, market cap, forward P/E,
        price/book, trailing EPS, dividend yield, beta, sector and industry.
        """
        return _fetch(symbol, _fundamentals)

    def get_historical_stock_prices(self, symbol: str, period: str = "1mo", interval: str = "1d") -> str:
        """Get historical OHLC prices and volume for a ticker, period and interval."""
        def history(stock):
            frame = stock.history(period=period, interval=interval, raise_errors=True)
            if frame.empty:
                return []
            return [
                dict(row, observed_at=_time(index))
                for index, row in frame.dropna(subset=["Close"]).to_dict("index").items()
            ]

        return _fetch(symbol, history)

    def get_company_news(self, symbol: str, num_stories: int = 3) -> str:
        """Get recent company news, including article publication times."""
        def news(stock):
            rows = []
            for item in (stock.news or [])[:num_stories]:
                story = item.get("content") or item
                if story.get("title"):
                    published = story.get("pubDate") or story.get("providerPublishTime")
                    rows.append(dict(story, observed_at=_time(published)))
            return rows

        return _fetch(symbol, news)


def create_research_tools() -> MarketTools:
    return MarketTools(
        enable_stock_price=True,
        enable_stock_fundamentals=True,
        enable_historical_prices=True,
        enable_company_news=True,
    )
