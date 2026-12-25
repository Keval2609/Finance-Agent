"""Exercise the ASGI application without network access."""

from datetime import datetime

import pytest
from agno.agent import Agent
from yfinance.exceptions import YFPricesMissingError

from app import config
from app.api import routes

pytestmark = pytest.mark.anyio
URL = "/v1/research"


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}


@pytest.mark.parametrize("body", [
    {"question": "What is the latest available price?", "ticker": "INFY.NS"},
    {"question": "What is the latest available price for INFY.NS?"},
    {"question": "Price?", "ticker": " infy.ns "},
])
async def test_quote(client, quotes, body):
    response = await client.post(URL, json=body)
    assert response.status_code == 200
    report = response.json()
    assert report["answer"] == "INFY.NS 1500 INR"
    assert report["status"] == "ok"
    assert report["sources"] == ["Yahoo Finance"]
    assert report["warnings"] == []
    stamp, = report["data_timestamps"]
    assert stamp["ticker"] == "INFY.NS"
    assert stamp["source"] == "Yahoo Finance"
    assert stamp["observed_at"] == "2023-11-14T22:13:20Z"
    assert datetime.fromisoformat(stamp["retrieved_at"]).tzinfo is not None


async def test_comparison(client, quotes):
    body = {"question": "Compare INFY.NS and TCS.NS"}
    result = (await client.post(URL, json=body)).json()
    first, second = result["data_timestamps"]
    assert first["observed_at"] != second["observed_at"]
    del quotes["TCS.NS"]["regularMarketTime"]
    result = (await client.post(URL, json=body)).json()
    first, second = result["data_timestamps"]
    assert result["status"] == "ok"
    assert first["ticker"] == "INFY.NS" and first["observed_at"]
    assert second["ticker"] == "TCS.NS" and second["observed_at"] is None
    assert len(result["warnings"]) == 1 and "TCS.NS" in result["warnings"][0]


@pytest.mark.parametrize("body", [
    {}, {"question": "  "}, {"question": "price", "ticker": ""},
    {"question": "price", "ticker": "INFY..NS"}, {"question": "price", "ticker": "a b"},
    {"question": "price", "ticker": "x/private"}, {"question": "price", "extra": True},
])
async def test_invalid(client, monkeypatch, body):
    monkeypatch.setattr(routes, "create_groq_model", lambda: pytest.fail("provider reached"))
    response = await client.post(URL, json=body)
    assert response.status_code == 422
    assert response.json()["status"] == "invalid_input"
    assert "private" not in response.text


@pytest.mark.parametrize("question", ["INFY.NS price", "No tools", "INFY.NS and TCS.NS"])
async def test_no_guess(client, quotes, question):
    quotes["INFY.NS"] = {}
    response = await client.post(URL, json={"question": question})
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_data"
    assert response.json()["warnings"]
    assert "999" not in response.text


@pytest.mark.parametrize("error,code,status", [
    (YFPricesMissingError("INFY.NS", "", yahoo_reason="Symbol not found"), 404, "unknown_ticker"),
    (YFPricesMissingError("INFY.NS", "private"), 200, "insufficient_data"),
    (ConnectionError("private"), 503, "data_unavailable"),
    (TimeoutError("private"), 504, "timeout"),
])
async def test_market_failure(client, quotes, error, code, status):
    quotes["INFY.NS"] = error
    response = await client.post(URL, json={"question": "INFY.NS price"})
    assert response.status_code == code
    assert response.json()["status"] == status
    assert "private" not in response.text


@pytest.mark.parametrize("error,code,status", [
    (RuntimeError("private"), 502, "provider_error"),
    (TimeoutError("private"), 504, "timeout"),
])
async def test_provider_failure(client, monkeypatch, error, code, status):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(Agent, "run", fail)
    response = await client.post(URL, json={"question": "price?"})
    assert response.status_code == code
    assert response.json()["status"] == status
    assert "private" not in response.text


async def test_cloudflare(client, quotes, monkeypatch):
    monkeypatch.setattr(config, "RESEARCH_PROVIDER", "cloudflare")
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "demo")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "fake-token")
    response = await client.post(URL, json={"question": "INFY.NS price"})
    assert response.json()["status"] == "ok"


async def test_agno_tool_round_trip(client, monkeypatch):
    """Exercise Agno's actual tool registration, dispatch and result serialization."""
    from types import SimpleNamespace
    from unittest.mock import Mock

    from agno.models.groq import Groq
    from groq.types.chat import ChatCompletion

    from app.tools import market

    def completion(message, reason):
        return ChatCompletion(
            id="offline", created=1700000000, model="fake", object="chat.completion",
            choices=[{"index": 0, "finish_reason": reason, "message": message}],
        )

    tool = {"id": "quote", "type": "function", "function": {
        "name": "get_current_stock_price", "arguments": '{"symbol":"INFY.NS"}',
    }}
    invoke = Mock(side_effect=[
        completion({"role": "assistant", "content": "Let me check.", "tool_calls": [tool]}, "tool_calls"),
        completion({"role": "assistant", "content": "INFY.NS 1500 INR"}, "stop"),
    ])
    sdk = Mock()
    sdk.chat.completions.create = invoke
    monkeypatch.setattr(Groq, "get_client", lambda self: sdk)
    monkeypatch.setattr(market.yf, "Ticker", lambda symbol: SimpleNamespace(
        info={"regularMarketPrice": 1500, "currency": "INR", "regularMarketTime": 1700000000}
    ))
    response = await client.post(URL, json={"question": "What is the latest available price?", "ticker": "INFY.NS"})
    assert response.json()["status"] == "ok", response.text
    assert response.json()["answer"] == "INFY.NS 1500 INR"
    assert invoke.call_count == 2
    assert response.json()["data_timestamps"][0]["observed_at"] == "2023-11-14T22:13:20Z"


@pytest.fixture
def fundamentals(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from app.tools import market

    info = {"longName": "Infosys", "currency": "INR", "fiftyTwoWeekHigh": 1728,
            "fiftyTwoWeekLow": 980.4, "regularMarketPrice": 1083.5}
    lookup = Mock(return_value=SimpleNamespace(info=info))
    monkeypatch.setattr(market.yf, "Ticker", lookup)
    monkeypatch.setattr(Agent, "run", lambda *a, **kw: pytest.fail("Unexpected inference"))
    return info, lookup


@pytest.mark.parametrize("provider", ["groq", "cloudflare"])
async def test_infosys_range(client, fundamentals, monkeypatch, provider):
    monkeypatch.setattr(config, "RESEARCH_PROVIDER", provider)
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "demo")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "fake")
    response = await client.post(URL, json={
        "question": "what is 52 week high and low of infosys?", "ticker": "INFY.NS",
    })
    data = response.json()
    assert data["status"] == "ok"
    assert data["answer"] == "Infosys (INFY.NS)\n52-week high: ₹1,728.00\n52-week low: ₹980.40"
    fundamentals[1].assert_called_once_with("INFY.NS")
    stamp, = data["data_timestamps"]
    assert stamp["tool"] == "get_stock_fundamentals"
    assert stamp["observed_at"] is None
    assert data["sources"] == ["Yahoo Finance"]
    assert "no observation time" in data["warnings"][0]


@pytest.mark.parametrize("question,line", [
    ("52w high", "52-week high: 1,728.00"),
    ("What is the 52-week low for INFY.NS?", "52-week low: 980.40"),
])
async def test_single_level_without_currency(client, fundamentals, question, line):
    del fundamentals[0]["currency"]
    response = await client.post(URL, json={"question": question, "ticker": "INFY.NS"})
    assert response.json()["answer"] == "Infosys (INFY.NS)\n" + line


@pytest.mark.parametrize("value", [None, float("inf"), "unknown", False])
async def test_partial_range(client, fundamentals, value):
    fundamentals[0]["fiftyTwoWeekLow"] = value
    response = await client.post(URL, json={"question": "52-week range", "ticker": "INFY.NS"})
    report = response.json()
    assert report["status"] == "insufficient_data"
    assert report["answer"] == "Infosys (INFY.NS)\n52-week high: ₹1,728.00"
    assert any("52-week low" in warning for warning in report["warnings"])


async def test_empty_range(client, fundamentals):
    fundamentals[0].clear()
    response = await client.post(URL, json={"question": "52 week low", "ticker": "INFY.NS"})
    assert response.json()["status"] == "insufficient_data"
    assert response.json()["answer"] == "Insufficient data to answer the question."


async def test_range_market_error(client, quotes):
    quotes["INFY.NS"] = ConnectionError("private")
    response = await client.post(URL, json={"question": "52w high", "ticker": "INFY.NS"})
    assert response.status_code == 503
    assert response.json()["status"] == "data_unavailable"
    assert "private" not in response.text
