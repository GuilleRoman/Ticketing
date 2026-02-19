import os

import pytest


@pytest.fixture(autouse=True)
def set_test_env(monkeypatch):
    """Ensure tests have required env vars without needing a real API key."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key-for-testing")
    monkeypatch.setenv("ROUTING_CONFIG_PATH", os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "routing_config.json"
    ))
    # Reset cached settings and LLM client between tests
    import config
    import llm
    config._settings = None
    llm._client = None
    yield
    config._settings = None
    llm._client = None
