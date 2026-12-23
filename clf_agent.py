"""Ask one stock research question from the command line."""

import argparse
import os
from pathlib import Path

from agno.agent import Agent
from agno.models.openai.like import OpenAILike
from agno.tools.yfinance import YFinanceTools
from dotenv import load_dotenv

from news_agent import create_news_agent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--news", action="store_true", help="Summarize company news")
    parser.add_argument("question", nargs="?", help="A question in quotes")
    args = parser.parse_args()

    load_dotenv(Path(__file__).with_name(".env"))
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

    if not account_id or not api_token:
        parser.error(
            "Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in the .env file beside finance_agent.py."
        )

    question = (args.question or input("Ask about a stock: ")).strip()
    if not question:
        parser.error("Enter a question, including a ticker such as AAPL.")

    model = OpenAILike(
        id="@cf/zai-org/glm-4.7-flash",
        api_key=api_token,
        base_url=f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
    )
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
