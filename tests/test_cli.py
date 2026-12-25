"""Exercise both entry points without contacting models or Yahoo Finance."""

import sys

import pytest
from agno.agent import Agent
from agno.run.agent import RunOutput
from agno.run.base import RunStatus

import clf_agent
import cli
import finance_agent
from app import config


@pytest.fixture(autouse=True)
def fake_settings(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "fake-key")
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "demo")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "fake-token")
    monkeypatch.setattr(config, "GROQ_MODEL_ID", "test-groq")
    monkeypatch.setattr(config, "CLOUDFLARE_MODEL_ID", "test-cloudflare")


@pytest.mark.parametrize("entry,provider", [(finance_agent, "groq"), (clf_agent, "cloudflare")])
@pytest.mark.parametrize("news", [False, True])
@pytest.mark.parametrize("interactive", [False, True])
def test_script_modes(entry, provider, news, interactive, monkeypatch, capsys):
    question = "Compare INFY.NS and TCS.NS"
    args = [entry.__file__]
    if news:
        args.append("--news")
    if interactive:
        replies = iter(["", question, "quit"])
        monkeypatch.setattr("builtins.input", lambda prompt: next(replies))
    else:
        args.append(question)
    monkeypatch.setattr(sys, "argv", args)

    def fake_run(agent, text, *, stream):
        assert not stream
        assert text == question
        assert agent.model.id == f"test-{provider}"
        assert len(agent.tools) == 1
        assert len(agent.tools[0].functions) == (1 if news else 4)
        return RunOutput(status=RunStatus.completed, content="**Result**")

    monkeypatch.setattr(Agent, "run", fake_run)
    entry.main()
    assert "Result" in capsys.readouterr().out


def test_interactive_session(monkeypatch, capsys):
    replies = iter(["invalid", "2", "  ", "AAPL", "failed", "MSFT", " Quit "])
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))
    questions = []

    def fake_run(agent, text, *, stream):
        assert agent.model.id == "test-cloudflare"
        questions.append(text)
        if text == "failed":
            raise TimeoutError
        return RunOutput(status=RunStatus.completed, content=f"Answer for {text}")

    monkeypatch.setattr(Agent, "run", fake_run)
    cli.main([])
    assert questions == ["AAPL", "failed", "MSFT"]
    output = capsys.readouterr().out
    assert "Answer for AAPL" in output
    assert "Provider timed out" in output
    assert "Answer for MSFT" in output
    assert "Goodbye!" in output


def test_quit_before_provider_setup(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    replies = iter(["quit"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))
    cli.main([])


def test_provider_override_and_failed_run(monkeypatch, capsys):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")

    def failed_run(agent, text, *, stream):
        assert agent.model.id == "test-cloudflare"
        return RunOutput(status=RunStatus.error, content="internal details")

    monkeypatch.setattr(Agent, "run", failed_run)
    with pytest.raises(SystemExit) as error:
        cli.main(["--provider", "cloudflare", "AAPL"])
    assert error.value.code == 1
    message = capsys.readouterr().err
    assert "did not complete" in message
    assert "internal details" not in message


@pytest.mark.parametrize("args", [["  "], ["--provider", "unknown", "AAPL"]])
def test_invalid_input(args):
    with pytest.raises(SystemExit) as error:
        cli.main(args)
    assert error.value.code == 2
