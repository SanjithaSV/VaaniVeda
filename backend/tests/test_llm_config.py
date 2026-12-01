from app.config import is_api_key_set, settings
from app.services.llm_provider import redact_secrets, validate_llm_configuration


def test_placeholder_and_empty_keys_are_rejected():
    assert is_api_key_set("") is False
    assert is_api_key_set("   ") is False
    assert is_api_key_set("your_api_key_here") is False
    assert is_api_key_set("replace_me_12345") is False
    assert is_api_key_set("short") is False
    assert is_api_key_set("AIzaSyDummyValidLookingKey12345") is True


def test_provider_switching_and_missing_key_validation(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")

    for prov, env_name in (
        ("gemini", "GEMINI_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("groq", "GROQ_API_KEY"),
    ):
        monkeypatch.setattr(settings, "llm_provider", prov)
        res = validate_llm_configuration()
        assert res.is_valid is False
        assert res.external_configured is False
        assert env_name in (res.message or "")

    # Invalid provider name
    monkeypatch.setattr(settings, "llm_provider", "unknown_llm")
    bad = validate_llm_configuration()
    assert bad.is_valid is False
    assert "Invalid LLM_PROVIDER" in (bad.message or "")

    # Selecting groq with a valid key succeeds
    monkeypatch.setattr(settings, "groq_api_key", "gsk_test_valid_key_987654321")
    monkeypatch.setattr(settings, "llm_provider", "groq")
    ok_groq = validate_llm_configuration()
    assert ok_groq.is_valid is True
    assert ok_groq.external_configured is True
    assert ok_groq.active_provider.startswith("groq:")

    # Selecting gemini with a valid key succeeds
    monkeypatch.setattr(settings, "gemini_api_key", "AIzaSyTestValidKey987654321")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    ok_gem = validate_llm_configuration()
    assert ok_gem.is_valid is True
    assert ok_gem.active_provider.startswith("gemini:")

    # Selecting openai with a valid key succeeds
    monkeypatch.setattr(settings, "openai_api_key", "sk-test-valid-openai-key-987654")
    monkeypatch.setattr(settings, "llm_provider", "openai")
    ok_oai = validate_llm_configuration()
    assert ok_oai.is_valid is True
    assert ok_oai.active_provider.startswith("openai:")


def test_redact_secrets_never_leaks_keys(monkeypatch):
    fake_groq = "gsk_superSecretGroqKey999888"
    fake_oai = "sk-superSecretOpenAIKey111222"
    fake_gem = "AIzaSySuperSecretGeminiKey333444"
    monkeypatch.setattr(settings, "groq_api_key", fake_groq)
    monkeypatch.setattr(settings, "openai_api_key", fake_oai)
    monkeypatch.setattr(settings, "gemini_api_key", fake_gem)

    sample = (
        f"Failed calling url https://example.com?key={fake_gem} "
        f"with Authorization: Bearer {fake_oai} and groq={fake_groq}"
    )
    cleaned = redact_secrets(sample)
    assert fake_groq not in cleaned
    assert fake_oai not in cleaned
    assert fake_gem not in cleaned
    assert "[REDACTED]" in cleaned


def test_system_status_endpoint_never_exposes_api_keys(client, monkeypatch):
    fake_key = "gsk_neverExposeToFrontend123456"
    monkeypatch.setattr(settings, "groq_api_key", fake_key)
    monkeypatch.setattr(settings, "llm_provider", "groq")

    resp = client.get("/api/system/status")
    assert resp.status_code == 200
    raw_text = resp.text
    assert fake_key not in raw_text
    body = resp.json()
    assert body["llm_config_valid"] is True
    assert body["llm_providers_available"]["groq"] is True
    assert body["llm_active_provider"].startswith("groq:")
