"""Keep local credentials out of offline tests."""

import os

import pytest

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["AGNO_TELEMETRY"] = "false"
os.environ["LOGFIRE_MODE"] = "off"
os.environ["LOGFIRE_TOKEN"] = ""


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(monkeypatch):
    from httpx import ASGITransport, AsyncClient

    from app import config
    from app.main import app

    monkeypatch.setattr(config, "RESEARCH_PROVIDER", "groq")
    monkeypatch.setattr(config, "GROQ_API_KEY", "fake-key")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as session:
        yield session


@pytest.fixture
def quotes(monkeypatch):
    """Run the real quote tools with fake market data and a scripted agent."""
    import json
    from types import SimpleNamespace

    from agno.agent import Agent
    from agno.models.response import ToolExecution
    from agno.run.agent import RunOutput
    from agno.run.base import RunStatus

    from app.tools import market

    data = {
        "INFY.NS": {"regularMarketPrice": 1500, "currency": "INR", "regularMarketTime": 1700000000},
        "TCS.NS": {"regularMarketPrice": 3500, "currency": "INR", "regularMarketTime": 1700000060},
    }

    def fake_ticker(symbol):
        info = data[symbol]
        if callable(info):
            info = info()
        if isinstance(info, Exception):
            raise info
        return SimpleNamespace(info=info)

    def fake_run(agent, question, *, stream):
        calls = []
        answers = []
        for symbol in data:
            if symbol not in question:
                continue
            result = agent.tools[0].get_current_stock_price(symbol)
            calls.append(ToolExecution(tool_name="get_current_stock_price",
                                       tool_args={"symbol": symbol}, result=result))
            for row in json.loads(result)["observations"]:
                answers.append(f"{symbol} {row['price']} {row['currency']}")
        return RunOutput(status=RunStatus.completed, tools=calls,
                         content=", ".join(answers) or "Unsupported guess 999")

    monkeypatch.setattr(market.yf, "Ticker", fake_ticker)
    monkeypatch.setattr(Agent, "run", fake_run)
    return data
