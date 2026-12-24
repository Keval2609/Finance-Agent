from agno.models.openai.like import OpenAILike

from app import config


def create_cloudflare_model() -> OpenAILike:
    """Build an Agno model using the Cloudflare Workers AI endpoint."""
    if not config.CLOUDFLARE_ACCOUNT_ID:
        raise ValueError("Set CLOUDFLARE_ACCOUNT_ID to use Cloudflare.")
    if not config.CLOUDFLARE_API_TOKEN:
        raise ValueError("Set CLOUDFLARE_API_TOKEN to use Cloudflare.")

    return OpenAILike(
        id=config.CLOUDFLARE_MODEL_ID,
        api_key=config.CLOUDFLARE_API_TOKEN,
        base_url=f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/ai/v1",
    )
