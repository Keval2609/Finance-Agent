"""Ask one stock research question from the command line."""

import argparse
import os
from pathlib import Path

from agno.agent import Agent
from agno.models.groq import Groq
from agno.tools.yfinance import YFinanceTools
from dotenv import load_dotenv

from news_agent import create_news_agent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--news", action="store_true", help="Summarize company news")
    parser.add_argument("question", nargs="?", help="A question in quotes")
    args = parser.parse_args()

    load_dotenv(Path(__file__).with_name(".env"))
    if not os.getenv("GROQ_API_KEY", "").strip():
        parser.error("Set GROQ_API_KEY in the .env file beside finance_agent.py.")

    question = (args.question or input("Ask about a stock: ")).strip()
    if not question:
        parser.error("Enter a question, including a ticker such as AAPL.")

    model = Groq(id="qwen/qwen3.8-27b")
    if args.news:
        create_news_agent(model).print_response(question)
        return

    agent = Agent(
        model=model,
        tools=[YFinanceTools(all=True)],
        instructions=[
            "Use Yahoo Finance tools for market data. Never invent missing values.",
            "Preserve ticker suffixes such as .NS. Ask for clarification if ambiguous.",
            "Name the source and report currency and quote time when available. "
            "Flag missing timestamps and explain that prices may be delayed.",
            "Use a table for comparisons and explain financial terms simply.",
            "Provide research only. Avoid personalized trading advice.",
        ],
        markdown=True,
    )
    agent.print_response(question)


if __name__ == "__main__":
    main()
