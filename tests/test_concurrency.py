"""A waiting market request must not block unrelated research."""

import asyncio
from threading import Event

import pytest

from app.api import routes

pytestmark = pytest.mark.anyio


async def test_isolation(client, quotes):
    started, release = Event(), Event()

    def wait_for_market():
        started.set()
        assert release.wait(10)
        return {"regularMarketPrice": 123, "currency": "INR"}

    quotes["INFY.NS"] = wait_for_market
    slow = asyncio.create_task(client.post("/v1/research", json={"question": "INFY.NS"}))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        fast = await asyncio.wait_for(client.post("/v1/research", json={"question": "TCS.NS"}), 5)
        assert not slow.done()
        assert fast.json()["status"] == "ok"
        assert fast.json()["warnings"] == []
        assert "INFY.NS" not in fast.text
    finally:
        release.set()
    result = await slow
    assert "TCS.NS" not in result.text
    assert "INFY.NS" in result.json()["warnings"][0]


async def test_deadline(client, quotes, monkeypatch):
    release = Event()
    quotes["INFY.NS"] = lambda: release.wait(5)
    monkeypatch.setattr(routes, "REQUEST_TIMEOUT", 0.1)
    try:
        response = await client.post("/v1/research", json={"question": "INFY.NS"})
        assert response.status_code == 504
        assert response.json()["status"] == "timeout"
    finally:
        release.set()
