import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DOTENV_PATH: Path = PROJECT_ROOT / ".env"

load_dotenv(dotenv_path=DOTENV_PATH)
LOGFIRE_MODE = os.getenv("LOGFIRE_MODE", "off").strip().lower()
LOGFIRE_TOKEN = os.getenv("LOGFIRE_TOKEN", "").strip()
RESEARCH_PROVIDER = os.getenv("RESEARCH_PROVIDER", "groq").strip().lower()

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
CLOUDFLARE_API_TOKEN: str = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CLOUDFLARE_ACCOUNT_ID: str = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
GROQ_MODEL_ID: str = os.getenv("GROQ_MODEL_ID", "").strip() or "qwen/qwen3.8-27b"
CLOUDFLARE_MODEL_ID: str = os.getenv("CLOUDFLARE_MODEL_ID", "").strip() or "@cf/zai-org/glm-4.7-flash"
