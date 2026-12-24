"""Run the shared CLI with Cloudflare as the default provider."""

from cli import main as run_cli


def main():
    run_cli(default_provider="cloudflare")


if __name__ == "__main__":
    main()
