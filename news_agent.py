"""Compatibility entry point for company news briefings."""

from app.agents.factory import create_agent


def create_news_agent(model):
    return create_agent(model, news=True)
