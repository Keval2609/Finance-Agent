"""Ask stock research questions interactively or pass one question in quotes."""

import argparse

from rich.console import Console
from rich.markdown import Markdown

from app.providers.cloudflare import create_cloudflare_model
from app.providers.groq import create_groq_model
from app.services.research import ResearchError, run_research


def choose_provider(console: Console, default: str) -> str | None:
    choices = {"1": "groq", "2": "cloudflare"}
    console.print("Choose a provider (1) Groq  (2) Cloudflare")
    while True:
        try:
            choice = input(f"Provider (Enter for {default}, quit to exit): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            console.print()
            return None
        if choice == "quit":
            return None
        if not choice:
            return default
        provider = choices.get(choice, choice)
        if provider in choices.values():
            return provider
        console.print("Enter 1, 2, groq or cloudflare.")


def main(argv: list[str] | None = None, *, default_provider: str = "groq") -> None:
    providers = {"groq": create_groq_model, "cloudflare": create_cloudflare_model}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", choices=providers,
        help=f"Skip provider selection (default: {default_provider})",
    )
    parser.add_argument("--news", action="store_true", help="Summarize company news")
    parser.add_argument("question", nargs="?", help="Omit to ask questions until you type quit")
    args = parser.parse_args(argv)

    console = Console()
    provider = args.provider
    if provider is None and args.question is None:
        provider = choose_provider(console, default_provider)
        if provider is None:
            return

    try:
        model = providers[provider or default_provider]()
    except ValueError as error:
        parser.error(str(error))

    def ask(question: str) -> None:
        report = run_research(question, model, news=args.news)
        if args.question is None:
            console.print("Agent:", style="bold")
        console.print(Markdown(report.answer))
        for warning in report.warnings:
            console.print(warning, style="yellow", markup=False)

    if args.question is not None:
        try:
            ask(args.question)
        except ValueError as error:
            parser.error(str(error))
        except ResearchError as error:
            parser.exit(1, f"{error}\n")
        return

    console.print("Ask a question or type quit to exit.")
    try:
        while True:
            question = input("You: ").strip()
            if question.casefold() == "quit":
                break
            if not question:
                continue
            try:
                ask(question)
            except (ValueError, ResearchError) as error:
                console.print(str(error), style="red", markup=False)
    except (EOFError, KeyboardInterrupt):
        console.print()
    console.print("Agent: Goodbye!")


if __name__ == "__main__":
    main()
