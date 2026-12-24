"""Ask one stock research question or request a company news briefing."""

import argparse

from rich.console import Console
from rich.markdown import Markdown

from app.providers.cloudflare import create_cloudflare_model
from app.providers.groq import create_groq_model
from app.services.research import ResearchError, run_research


def main(argv: list[str] | None = None, *, default_provider: str = "groq") -> None:
    providers = {"groq": create_groq_model, "cloudflare": create_cloudflare_model}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", choices=providers, default=default_provider,
        help="Model provider (default: %(default)s)",
    )
    parser.add_argument("--news", action="store_true", help="Summarize company news")
    parser.add_argument("question", nargs="?", help="A question in quotes")
    args = parser.parse_args(argv)

    try:
        model = providers[args.provider]()
        question = args.question if args.question is not None else input("Ask about a stock: ")
        report = run_research(question, model, news=args.news)
    except EOFError:
        parser.error("Enter a question or pass it in quotes.")
    except ValueError as error:
        parser.error(str(error))
    except ResearchError as error:
        parser.exit(1, f"{error}\n")

    console = Console()
    console.print(Markdown(report.answer))
    for warning in report.warnings:
        console.print(warning, style="yellow", markup=False)


if __name__ == "__main__":
    main()
