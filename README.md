# Finance Agent

Ask a stock research question from the command line. Agno connects a language model to Yahoo Finance through `YFinanceTools`. Each run answers one question and exits.

Choose one provider. Both scripts use the same research tools and instructions.

| Provider | Script | Model configured in the script |
| --- | --- | --- |
| Groq | `finance_agent.py` | `qwen/qwen3.8-27b` |
| Cloudflare Workers AI | `clf_agent.py` | `@cf/zai-org/glm-4.7-flash` |

## 1. Install dependencies

Open PowerShell in the project folder. With Python 3.13 and [uv](https://docs.astral.sh/uv/) installed, create a virtual environment if you don't already have one.

```powershell
uv venv --python 3.13 .venv
```

Install the packages from [requirements.txt](requirements.txt).

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
```

The commands below use the virtual environment's Python directly, so activation is optional.

## 2. Configure your provider

Set the variables for your chosen provider in your shell or in a local `.env` file beside the scripts. Existing shell variables take precedence. Keep credentials private and out of version control.

For **Groq**, create a key in the [Groq Console](https://console.groq.com/keys).

```dotenv
GROQ_API_KEY=your_groq_api_key
```

For **Cloudflare Workers AI**, use your Cloudflare account ID and an API token with access to Workers AI.

```dotenv
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_api_token
```

The Cloudflare script uses the OpenAI-compatible client with your Cloudflare token. It does not require an OpenAI API key.

## 3. Ask a question

Run the command for your provider. Both require internet access.

**Groq**

```powershell
.\.venv\Scripts\python.exe finance_agent.py "Compare TCS.NS and INFY.NS by market cap and trailing P/E in a table."
```

**Cloudflare Workers AI**

```powershell
.\.venv\Scripts\python.exe clf_agent.py "What is the latest available AAPL price? Include the currency and quote time."
```

Omit the quoted question to enter it at the `Ask about a stock` prompt. Use the full Yahoo Finance ticker, including exchange suffixes such as `.NS` for NSE listings.

## Financial news

Add `--news` to request a company briefing from Yahoo Finance. This mode uses the same provider credentials as the regular research command.

```powershell
.\.venv\Scripts\python.exe finance_agent.py --news "Summarize recent news about RELIANCE.NS"
.\.venv\Scripts\python.exe clf_agent.py --news "What are the latest three headlines for MSFT?"
```

The agent requests five stories per ticker by default and summarizes relevant items with publisher, date and link when available. Coverage depends on the Yahoo Finance feed. An empty result does not mean that nothing happened. Omit `--news` for questions combining news with prices or fundamentals.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Missing API credentials | Check the variable names for the script you ran. A stale shell variable can override a value in the local file. |
| `ModuleNotFoundError` | Repeat the install command and run the script with the same virtual environment. |
| Model unavailable or unknown | Check the model IDs available to your provider account. If needed, update the model `id` in the relevant script to one that supports tool calling. |
| Missing or delayed quotes | Verify the ticker and exchange. Check the quote timestamp and currency before comparing prices. |

The agent is designed for research. Market data may be delayed or incomplete, and model summaries can contain errors. Verify important figures against the original source.
