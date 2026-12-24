"""Run the shared CLI with Groq as the default provider."""

from cli import main as run_cli


def main():
    run_cli(default_provider="groq")


if __name__ == "__main__":
    main()
