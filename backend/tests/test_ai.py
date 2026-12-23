import httpx
import pytest

from app.ai import client as ai_client
from app.ai import settings_store


# ---------- app.ai.client.generate_text ----------

def test_openai_happy_path(monkeypatch):
    def fake_post(url, *, headers, json, timeout):
        assert url == "https://api.openai.com/v1/chat/completions"
        assert headers["Authorization"] == "Bearer sk-test"
        assert json["messages"][1]["content"] == "hello"
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi there"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    out = ai_client.generate_text("system", "hello", provider="openai", api_key="sk-test")
    assert out == "hi there"


def test_openai_missing_key_raises():
    with pytest.raises(ai_client.AIError, match="No OpenAI API key"):
        ai_client.generate_text("system", "hello", provider="openai", api_key=None)


def test_openai_401_raises_clear_error(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(401, json={"error": {"message": "bad key"}}))
    with pytest.raises(ai_client.AIError, match="rejected the API key"):
        ai_client.generate_text("system", "hello", provider="openai", api_key="sk-bad")


def test_openai_network_error_raises(monkeypatch):
    def fake_post(*a, **k):
        raise httpx.ConnectError("boom")

    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(ai_client.AIError, match="Could not reach OpenAI"):
        ai_client.generate_text("system", "hello", provider="openai", api_key="sk-test")


def test_anthropic_happy_path(monkeypatch):
    def fake_post(url, *, headers, json, timeout):
        assert url == "https://api.anthropic.com/v1/messages"
        assert headers["x-api-key"] == "ak-test"
        return httpx.Response(200, json={"content": [{"type": "text", "text": "hi"}, {"type": "text", "text": " there"}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    out = ai_client.generate_text("system", "hello", provider="anthropic", api_key="ak-test")
    assert out == "hi there"


def test_anthropic_missing_key_raises():
    with pytest.raises(ai_client.AIError, match="No Claude API key"):
        ai_client.generate_text("system", "hello", provider="anthropic", api_key=None)


def test_ollama_happy_path(monkeypatch):
    def fake_post(url, *, json, timeout):
        assert url == "http://localhost:11434/api/chat"
        assert json["stream"] is False
        return httpx.Response(200, json={"message": {"content": "local reply"}})

    monkeypatch.setattr(httpx, "post", fake_post)
    out = ai_client.generate_text("system", "hello", provider="ollama", api_key=None)
    assert out == "local reply"


def test_ollama_unreachable_raises_clear_error(monkeypatch):
    def fake_post(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(ai_client.AIError, match="Could not reach the local Ollama server"):
        ai_client.generate_text("system", "hello", provider="ollama", api_key=None)


def test_unknown_provider_raises():
    with pytest.raises(ai_client.AIError, match="Unknown AI provider"):
        ai_client.generate_text("system", "hello", provider="bogus", api_key="x")


def test_test_connection_returns_reply(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}))
    assert ai_client.test_connection(provider="openai", api_key="sk-test") == "ok"


# ---------- app.ai.settings_store ----------

def test_settings_round_trip_never_exposes_key_publicly():
    public = settings_store.save("openai", api_key="sk-secret", model="gpt-4o-mini")
    assert public["provider"] == "openai"
    assert public["model"] == "gpt-4o-mini"
    assert public["api_key_set"] is True
    assert "api_key" not in public

    secret = settings_store.get_secret()
    assert secret["api_key"] == "sk-secret"

    public_again = settings_store.get_public()
    assert public_again["api_key_set"] is True
    assert "api_key" not in public_again


def test_settings_updating_provider_keeps_existing_key_unless_cleared():
    settings_store.save("openai", api_key="sk-keep-me")
    settings_store.save("openai", model="gpt-4o")  # no api_key passed -- should keep the old one
    assert settings_store.get_secret()["api_key"] == "sk-keep-me"

    settings_store.save("openai", clear_api_key=True)
    assert settings_store.get_secret()["api_key"] is None
    assert settings_store.get_public()["api_key_set"] is False


def test_settings_rejects_unknown_provider():
    with pytest.raises(ValueError, match="provider must be one of"):
        settings_store.save("bogus-provider")


def test_settings_defaults_model_from_provider_when_none_given():
    public = settings_store.save("ollama")
    assert public["model"] == ai_client.DEFAULT_MODELS["ollama"]


def test_get_saved_api_key_for_only_returns_key_for_matching_provider():
    settings_store.save("openai", api_key="sk-openai-key")
    assert settings_store.get_saved_api_key_for("openai") == "sk-openai-key"
    # A saved OpenAI key must never be handed back for a different provider's test request.
    assert settings_store.get_saved_api_key_for("anthropic") is None
    assert settings_store.get_saved_api_key_for("ollama") is None


def test_get_saved_api_key_for_returns_none_when_nothing_saved():
    assert settings_store.get_saved_api_key_for("openai") is None
