from pathlib import Path

from streamlit.testing.v1 import AppTest

from accesscheck.retrieval import RetrievedPage, RetrievalError

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_invalid_configuration_preserves_findings_and_successes(monkeypatch):
    import app as module
    from accesscheck.ai import AIResult, AIStatus
    messages = []
    monkeypatch.setattr(module.st, "error", messages.append)
    scan = {"ai_results": {"pending": AIResult(), "done": AIResult(AIStatus.COMPLETE)}}
    module.configuration_error(scan)
    assert scan["ai_results"]["pending"].status == AIStatus.UNAVAILABLE
    assert scan["ai_results"]["done"].status == AIStatus.COMPLETE
    assert "quoted TOML" in messages[0]


def test_submission_displays_same_text_as_terminal(monkeypatch, capsys):
    fixture = Path(__file__).parent / "fixtures/accessible.html"
    monkeypatch.setattr("accesscheck.retrieval.fetch_html", lambda url: RetrievedPage(url, fixture.read_bytes()))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input[0].set_value("https://example.com")
    app.button[0].click().run()
    assert not app.exception
    assert app.success[0].value == "Analysis complete."
    assert app.code[0].value in capsys.readouterr().out
    assert "AC-16" in app.code[0].value


def test_error_clears_previous_results(monkeypatch):
    monkeypatch.setattr("accesscheck.retrieval.fetch_html", lambda url: RetrievedPage(url, b"<title>Test</title>"))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input[0].set_value("https://example.com")
    app.button[0].click().run()
    assert app.code
    app.text_input[0].set_value("ftp://example.com")
    app.button[0].click().run()
    assert app.error and not app.code
    assert not app.exception


def test_fetch_error_shows_no_results(monkeypatch):
    def unavailable(url):
        raise RetrievalError("Website timed out.")
    monkeypatch.setattr("accesscheck.retrieval.fetch_html", unavailable)
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input[0].set_value("https://example.com")
    app.button[0].click().run()
    assert "timed out" in app.error[0].value
    assert not app.code and not app.exception
