from unittest.mock import Mock

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from frontend import api_client
from frontend.components.report import MARKDOWN


def app():
    return AppTest.from_file("../frontend/main.py", default_timeout=15).run()


def click(ui, label):
    next(b for b in ui.button if b.label == label).click().run()
    assert not ui.exception


@pytest.fixture
def research(monkeypatch):
    report = api_client.Report(
        status="insufficient_data", answer="Infosys\n52-week high: ₹1,500.00",
        sources=["Yahoo Finance"], warnings=["Low missing"],
        data_timestamps=[dict(ticker="INFY.NS", tool="get_fundamentals",
                              source="Yahoo Finance", observed_at=None,
                              retrieved_at="2026-01-10T12:00:00Z")],
    )
    run = Mock(return_value=(report, "test-id"))
    monkeypatch.setattr(api_client, "research", run)
    return run


def test_history_and_partial_report(research):
    ui = app()
    click(ui, "What is the 52-week high and low of Infosys?")
    assert ui.text_input(key="ticker").value == "INFY.NS"
    research.assert_not_called()
    click(ui, "Run research")
    assert ui.warning
    row = ui.dataframe[0].value.iloc[0]
    assert row["Observed"] == "Observation time unavailable"
    assert row["Retrieved"].endswith("UTC")
    click(ui, "New research")
    assert not ui.dataframe
    ui.button(key="history_0").click().run()
    assert ui.dataframe
    research.assert_called_once()
    assert not app().session_state["history"]
    click(ui, "Clear history")
    click(ui, "Cancel")
    assert ui.session_state["history"]
    click(ui, "Clear history")
    click(ui, "Remove all")
    assert not ui.session_state["history"]
    assert not ui.text_input(key="question").value


def test_validation_and_retry(research):
    ui = app()
    ui.text_input(key="question").input("   ")
    click(ui, "Run research")
    assert ui.error
    research.assert_not_called()
    ui.text_input(key="question").input(" Range? ")
    ui.text_input(key="ticker").input(" infy.ns ")
    research.side_effect = api_client.ResearchFailure("Unknown ticker", "123")
    click(ui, "Run research")
    research.assert_called_once_with("Range?", "INFY.NS")
    assert ui.error and ui.text_input(key="ticker").value == "INFY.NS"
    research.side_effect = None
    click(ui, "Retry")
    assert not ui.error and len(ui.session_state["history"]) == 1


def test_report_markup():
    assert "<br" in MARKDOWN.render("Infosys\n52-week high: ₹1,500.00")
    assert "<table>" in MARKDOWN.render("|INFY.NS|TCS.NS|\n|---|---|\n|1|2|")
    html = MARKDOWN.render("<script>bad()</script> ![image](https://example.org)")
    assert "<script" not in html and "<img" not in html
