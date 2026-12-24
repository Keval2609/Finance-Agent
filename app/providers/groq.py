from agno.models.groq import Groq

from app import config


def create_groq_model() -> Groq:
    """Build the configured Groq model for an Agno agent."""
    if not config.GROQ_API_KEY:
        raise ValueError("Set GROQ_API_KEY to use Groq.")

    return Groq(id=config.GROQ_MODEL_ID, api_key=config.GROQ_API_KEY)
