import httpx
import pytest

pytest.importorskip("streamlit")
from frontend import api_client as client


def test_request_and_health(monkeypatch):
    monkeypatch.setenv("FINANCE_API_URL", "http://test/")
    calls = []

    def post(url, json, timeout):
        assert url == "http://test/v1/research"
        assert (timeout.connect, timeout.read) == (5, 70)
        calls.append(json)
        return httpx.Response(200, headers={"X-Request-ID": "example"}, json={
            "status": "ok", "answer": "Example", "sources": [],
            "warnings": [], "data_timestamps": [],
        })

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx, "get", lambda url, timeout: httpx.Response(
        200 if url == "http://test/health" else 404))
    assert client.available()
    assert client.research("Range?", "INFY.NS")[1] == "example"
    client.research("Compare INFY.NS and TCS.NS", "")
    assert calls == [{"question": "Range?", "ticker": "INFY.NS"},
                     {"question": "Compare INFY.NS and TCS.NS"}]


@pytest.mark.parametrize("code", [404, 422, 502, 503, 504, 500, 200])
def test_sanitized_failure(code, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(
        code, text="private details", headers={"X-Request-ID": "trace"}))
    with pytest.raises(client.ResearchFailure) as exc:
        client.research("Question", "")
    assert exc.value.request_id == "trace"
    assert str(exc.value) == client.ERRORS.get(code, client.UNEXPECTED)
    assert "private" not in str(exc.value)


@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ConnectError])
def test_network_errors(monkeypatch, failure):
    def fail(*args, **kwargs):
        raise failure("private details")

    monkeypatch.setattr(httpx, "post", fail)
    monkeypatch.setattr(httpx, "get", fail)
    assert not client.available()
    with pytest.raises(client.ResearchFailure) as exc:
        client.research("Question", "")
    assert "private" not in str(exc.value)


@pytest.mark.anyio
async def test_report_contract(client, quotes):
    quotes["INFY.NS"].update(fiftyTwoWeekHigh=1728, fiftyTwoWeekLow=980.40)
    response = await client.post("/v1/research", json={
        "question": "52-week range", "ticker": "INFY.NS",
    })
    from frontend.api_client import Report
    report = Report.model_validate_json(response.content)
    assert report.status == "ok"
    assert "1,728.00" in report.answer and "980.40" in report.answer
    assert report.data_timestamps[0].ticker == "INFY.NS"
    assert response.headers["X-Request-ID"]
