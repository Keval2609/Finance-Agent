# Finance Agent

Ask stock research questions from the command line or through the [FastAPI backend](#5-run-the-research-api). Both use the same Agno service and read-only Yahoo Finance tools.

Run `cli.py` with Groq (the default) or select Cloudflare Workers AI with `--provider cloudflare`. The original scripts still work.

| Provider | Original entry point | Model override | Default model |
| --- | --- | --- | --- |
| Groq | `finance_agent.py` | `GROQ_MODEL_ID` | `qwen/qwen3.8-27b` |
| Cloudflare Workers AI | `clf_agent.py` | `CLOUDFLARE_MODEL_ID` | `@cf/zai-org/glm-4.7-flash` |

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

## 3. Start an interactive session

```powershell
.\.venv\Scripts\python.exe cli.py
```

Choose `1` for Groq or `2` for Cloudflare. You can also type the provider name or press Enter for Groq. The provider stays the same until you type `quit`.

```text
You: Compare INFY.NS and TCS.NS by market cap.
Agent: [Answer]
You: What is the latest AAPL price?
Agent: [Answer]
You: quit
Agent: Goodbye!
```

Each question is independent. Include the ticker in each question. Use `--provider cloudflare` or `--provider groq` to skip the menu.

### Run a single question and exit

Research mode can fetch current prices, fundamentals, historical prices and company news. Use `--news` to limit the agent to company news. Live queries send your question to the selected provider and require internet access.

```powershell
.\.venv\Scripts\python.exe cli.py "Compare INFY.NS and TCS.NS by market cap."
.\.venv\Scripts\python.exe cli.py --provider cloudflare --news "Summarize recent MSFT news."
.\.venv\Scripts\python.exe cli.py --help
```

### Original entry points

Each script defaults to its original provider. You can override it with `--provider groq` or `--provider cloudflare`.

**Groq**

```powershell
.\.venv\Scripts\python.exe finance_agent.py "Compare TCS.NS and INFY.NS by market cap and trailing P/E in a table."
```

**Cloudflare Workers AI**

```powershell
.\.venv\Scripts\python.exe clf_agent.py "What is the latest available AAPL price? Include the currency and quote time."
```

Omit the quoted question to start an interactive session. Press Enter at the provider menu to use the script's default. Use the full Yahoo Finance ticker, including exchange suffixes such as `.NS` for NSE listings.

## Financial news

Add `--news` to request a company briefing from Yahoo Finance. This mode uses the same provider credentials as the regular research command.

```powershell
.\.venv\Scripts\python.exe finance_agent.py --news "Summarize recent news about RELIANCE.NS"
.\.venv\Scripts\python.exe clf_agent.py --news "What are the latest three headlines for MSFT?"
```

The agent requests five stories per ticker by default and summarizes relevant items with publisher, date and link when available. Coverage depends on the Yahoo Finance feed. An empty result does not mean that nothing happened. Omit `--news` for questions combining news with prices or fundamentals.

## 4. Use the service from Python

```python
from app.providers.groq import create_groq_model
from app.services.research import run_research

report = run_research("Show recent AAPL news", create_groq_model(), news=True)
print(report.answer)
print(report.tools_used)
print(report.warnings)
```

The report includes tool names, sources and observation times. Warnings flag incomplete tool results and missing timestamps. The CLI supports direct service calls without a running API server.

## 5. Run the research API

Configure the provider credentials from step 2. The API defaults to Groq. To use Cloudflare, set `$env:RESEARCH_PROVIDER = "cloudflare"` before starting the server.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [interactive docs](http://127.0.0.1:8000/docs) or check [health](http://127.0.0.1:8000/health). Health checks require no upstream access. In another PowerShell window, run

```powershell
$body = '{"question":"What is the latest available price?","ticker":"INFY.NS"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/research -ContentType 'application/json' -Body $body
```

Supply a nonblank question. The optional `ticker` accepts one symbol. For comparisons, include all symbols in the question, for example `Compare INFY.NS and TCS.NS`.

An illustrative HTTP 200 response using a fixed test quote follows.

```json
{
  "status": "ok",
  "answer": "INFY.NS 1500 INR",
  "sources": ["Yahoo Finance"],
  "data_timestamps": [{
    "ticker": "INFY.NS",
    "tool": "get_current_stock_price",
    "observed_at": "2023-11-14T22:13:20Z",
    "retrieved_at": "2023-11-14T22:14:00Z",
    "source": "Yahoo Finance"
  }],
  "warnings": []
}
```

Each timestamp identifies a quote, historical bar, publication or fundamentals snapshot. Missing observation times appear as `null` with a warning. Retrieval time records when the tool collected the data. Model-generated figures still need independent verification.

If a quote lookup returns no observations, the API can return HTTP 200 with this body.

```json
{
  "status": "insufficient_data",
  "answer": "Insufficient data to answer the question.",
  "sources": [],
  "data_timestamps": [],
  "warnings": ["INFY.NS returned no data from get_current_stock_price.", "No evidence for INFY.NS."]
}
```

Errors return `status` and a sanitized `message`.

| HTTP | Status | Meaning |
| --- | --- | --- |
| 422 | `invalid_input` | Invalid body, blank question or malformed ticker |
| 404 | `unknown_ticker` | Source explicitly rejected the symbol |
| 503 | `data_unavailable` | Market service failed |
| 502 | `provider_error` | Check provider configuration or availability |
| 504 | `timeout` | Upstream timeout or 60-second request deadline |

Each request creates a separate model and agent in the event loop's bounded thread pool. The HTTP deadline ends the wait for a response. A running blocking call can occupy its worker until the upstream operation finishes.

## 6. Run offline tests

Install the development requirements to include pytest and the runtime packages. Run from the project root.

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
uv pip check --python .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -m pytest -q tests
```

The tests disable local dotenv loading and use fake credentials and simulated responses. They cover provider setup, tool access, agent creation, research reports and both command-line modes.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Missing API credentials | Check the variable names for the script you ran. A stale shell variable can override a value in the local file. |
| `ModuleNotFoundError` | Repeat the install command and run the script with the same virtual environment. |
| Model unavailable or unknown | Check the model IDs available to your provider account. If needed, set `GROQ_MODEL_ID` or `CLOUDFLARE_MODEL_ID` to one that supports tool calling. |
| Missing or delayed quotes | Verify the ticker and exchange. Check the quote timestamp and currency before comparing prices. |

The agent is designed for research. Market data may be delayed or incomplete, and model summaries can contain errors. Verify important figures against the original source.
