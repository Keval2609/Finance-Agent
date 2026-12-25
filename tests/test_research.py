"""Offline research service tests."""

from unittest import TestCase
from unittest.mock import Mock, patch

from agno.models.base import Model
from agno.models.response import ToolExecution
from agno.run.agent import RunOutput
from agno.run.base import RunStatus

from app.services.research import ResearchError, run_research


@patch("app.services.research.create_agent")
class ResearchTests(TestCase):
    def test_research_and_news(self, factory):
        model = Mock(spec=Model)
        agent = factory.return_value
        agent.run.return_value = RunOutput(status=RunStatus.completed, content=" Answer ")
        for news in (False, True):
            with self.subTest(news=news):
                report = run_research(" Compare INFY.NS and TCS.NS ", model, news=news)
                factory.assert_called_with(model, news=news)
                agent.run.assert_called_with("Compare INFY.NS and TCS.NS", stream=False)
                self.assertEqual(report.answer, "Answer")
                self.assertEqual(report.tools_used, ())
                self.assertEqual(report.warnings, ())

    def test_blank_question_skips_agent(self, factory):
        with self.assertRaises(ValueError):
            run_research("   ", Mock(spec=Model))
        factory.assert_not_called()

    def test_partial_tool_failure(self, factory):
        factory.return_value.run.return_value = RunOutput(
            status=RunStatus.completed,
            content="Partial answer",
            tools=[
                ToolExecution(tool_name="get_current_stock_price"),
                ToolExecution(tool_name="get_company_news", tool_call_error=True),
            ],
        )
        report = run_research("AAPL price and news", Mock(spec=Model))
        self.assertEqual(report.tools_used, ("get_current_stock_price", "get_company_news"))
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("get_company_news", report.warnings[0])

    def test_failed_or_empty_run(self, factory):
        for status, content in (
            (RunStatus.error, "Provider error"),
            (RunStatus.cancelled, "Partial text"),
            (RunStatus.completed, None),
            (RunStatus.completed, "  "),
        ):
            with self.subTest(status=status, content=content):
                factory.return_value.run.return_value = RunOutput(status=status, content=content)
                with self.assertRaises(ResearchError):
                    run_research("AAPL", Mock(spec=Model))


def test_final_assistant_message():
    from agno.models.message import Message

    from app.services.research import _final_answer

    messages = [
        Message(role="assistant", content="First plan", tool_calls=[{"id": "1"}]),
        Message(role="tool", content="First data"),
        Message(role="assistant", content="Second plan", tool_calls=[{"id": "2"}]),
        Message(role="tool", content="More data"),
    ]
    result = RunOutput(content="Accumulated commentary", messages=messages)
    with TestCase().assertRaises(ResearchError):
        _final_answer(result)
    detail = "## Analysis\n" + "Full analysis. " * 100
    result.messages.append(Message(role="assistant", content=detail))
    assert _final_answer(result) == detail.strip()


@patch("app.services.research.create_agent")
def test_complex_or_ambiguous_range_uses_agent(factory):
    factory.return_value.run.return_value = RunOutput(status=RunStatus.completed, content="Analysis")
    for question, ticker, news in [
        ("Compare INFY.NS and TCS.NS 52-week highs", "INFY.NS", False),
        ("52-week high for INFY.NS and TCS.NS", "INFY.NS", False),
        ("52-week high for TCS.NS", "INFY.NS", False),
        ("52-week range as of May 2024", "INFY.NS", False),
        ("52-week high and explain the trend", "INFY.NS", False),
        ("52-week high", None, False),
        ("52-week high", "INFY.NS", True),
    ]:
        report = run_research(question, Mock(spec=Model), ticker=ticker, news=news)
        assert report.answer == "Analysis"


@patch("app.services.research.create_agent")
@patch("app.tools.market.yf.Ticker")
def test_conflicting_company_uses_agent(stock, factory):
    stock.return_value.info = {"longName": "Infosys Limited", "fiftyTwoWeekHigh": 1728}
    factory.return_value.run.return_value = RunOutput(
        status=RunStatus.completed, content="Which company did you mean?"
    )
    report = run_research("52-week high for Apple", Mock(spec=Model), ticker="INFY.NS")
    factory.return_value.run.assert_called_once()
    assert report.answer == "Which company did you mean?"
