"""Offline provider configuration tests."""

import pytest

from app import config
from app.providers.cloudflare import create_cloudflare_model
from app.providers.groq import create_groq_model


@pytest.fixture(autouse=True)
def empty_credentials(monkeypatch):
    for name in ("GROQ_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"):
        monkeypatch.setattr(config, name, "")


def test_groq_uses_only_its_own_settings(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "GROQ_MODEL_ID", "test-groq")
    model = create_groq_model()
    assert model.id == "test-groq"
    assert model.api_key == "test-key"


def test_cloudflare_uses_only_its_own_settings(monkeypatch):
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "demo")
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setattr(config, "CLOUDFLARE_MODEL_ID", "test-cloudflare")
    model = create_cloudflare_model()
    assert model.id == "test-cloudflare"
    assert model.api_key == "test-token"
    assert model.base_url == "https://api.cloudflare.com/client/v4/accounts/demo/ai/v1"


def test_missing_credentials(monkeypatch):
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        create_groq_model()
    with pytest.raises(ValueError, match="CLOUDFLARE_ACCOUNT_ID"):
        create_cloudflare_model()
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "demo")
    with pytest.raises(ValueError, match="CLOUDFLARE_API_TOKEN"):
        create_cloudflare_model()
