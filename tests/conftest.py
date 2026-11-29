import pytest


@pytest.fixture(autouse=True)
def no_live_ai(monkeypatch):
    """Tests must never send fixtures to a real provider or consume account quota."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    def blocked(*args, **kwargs):
        raise AssertionError("Live AI requests are disabled in tests")
    monkeypatch.setattr("accesscheck.ai.requests.post", blocked)
