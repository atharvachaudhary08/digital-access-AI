import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from accesscheck import analyze_html
from accesscheck.ai import AIError, AIStatus, validate_response
from accesscheck.report import filter_findings
from accesscheck.retrieval import RetrievedPage

APP = Path(__file__).resolve().parents[1] / "app.py"


def explanation(finding):
    return validate_response(json.dumps({
        "explanation": "<script>alert('not executed')</script>", "affected_users": ["Screen reader users"],
        "impact_example": "A person may not know the purpose.", "recommendation": "Name the control.",
        "corrected_html": '<button aria-label="Search"></button>', "code_withheld_reason": "",
        "improvement": "Communicates its purpose.",
        "manual_check": "Check the context." if finding.requires_verification else "",
    }), finding, False)


def launch(monkeypatch, html):
    monkeypatch.setattr("accesscheck.retrieval.fetch_html", lambda url: RetrievedPage(url, html.encode()))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input[0].set_value("https://example.com")
    return app.button[0].click().run()


def test_filters_pagination_and_no_repeated_api_calls(monkeypatch):
    calls = []
    def explain(self, rule, finding):
        calls.append(finding.finding_id)
        return explanation(finding)
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", explain)
    app = launch(monkeypatch, '<html lang="en"><title>Test</title>' + '<img>' * 21 + '<video></video></html>')
    assert not app.exception
    assert len(calls) == 22
    assert len([e for e in app.expander if e.label.startswith("AC-")]) == 20
    next(w for w in app.selectbox if w.label == "Page").select(2).run()
    assert len([e for e in app.expander if e.label.startswith("AC-")]) == 2
    app.checkbox[0].check().run()
    assert len([e for e in app.expander if e.label.startswith("AC-")]) == 1
    next(w for w in app.selectbox if w.label == "Accessibility check").select("AC-01").run()
    assert any("No findings match" in e.value for e in app.info)
    assert len(calls) == 22
    assert app.metric[0].value == "22"  # Summary is never filtered.


def test_retry_only_unavailable_and_new_scan_discards_previous(monkeypatch):
    calls = []
    def explain(self, rule, finding):
        calls.append(finding.finding_id)
        if len(calls) == 2:
            raise AIError("Temporary error")
        return explanation(finding)
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", explain)
    app = launch(monkeypatch, '<html lang="en"><title>Test</title><img><button></button></html>')
    old_id = app.session_state["scan"]["id"]
    assert any("partial" in t.value for t in app.text)
    next(b for b in app.button if b.label == "Retry unavailable explanations").click().run()
    assert len(calls) == 3
    assert calls[1] == calls[2] and calls[0] != calls[2]
    app.button[0].click().run()
    assert app.session_state["scan"]["id"] != old_id
    assert len(calls) == 5
    assert not app.exception


def test_generated_and_original_html_rendered_inertly(monkeypatch):
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", lambda self, rule, finding: explanation(finding))
    app = launch(monkeypatch, '<html lang="en"><title>Test</title><button onclick="alert(1)"></button></html>')
    assert any('onclick="alert(1)"' in c.value for c in app.code)
    assert any('aria-label="Search"' in c.value for c in app.code)
    assert any("<script>" in t.value for t in app.text)
    assert not any("<script>" in m.value for m in app.markdown)
    assert not app.exception


def test_missing_key_report_retains_all_rule_findings(monkeypatch):
    from accesscheck.ai import AIConfig
    monkeypatch.setattr("accesscheck.ai.load_config", lambda secrets=None: AIConfig())
    app = launch(monkeypatch, '<html lang="en"><title>Test</title><img></html>')
    assert app.metric[0].value == "1"
    assert any("Configure GROQ_API_KEY" in warning.value for warning in app.warning)
    assert app.session_state["scan"]["analysis"].results[0].findings
    assert all(r.status == AIStatus.UNAVAILABLE for r in app.session_state["scan"]["ai_results"].values())
    assert not app.exception


def test_combined_filters_keep_deterministic_order():
    a = analyze_html('<h1>X</h1><h3>Y</h3><img><video></video>', "fixture")
    assert [r.rule_id for r, f in filter_findings(a, verification_only=True)] == ["AC-05", "AC-08"]
    assert len(filter_findings(a, "AC-08", True)) == 1
    assert filter_findings(a, "AC-01", True) == []


def test_sidebar_retry_is_scoped_to_selected_check(monkeypatch):
    calls, failing = [], [True]
    def explain(self, rule, finding):
        calls.append(rule.rule_id)
        if failing[0]:
            raise AIError("Unavailable")
        return explanation(finding)
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", explain)
    app = launch(monkeypatch, '<html lang="en"><title>Test</title><img><button></button></html>')
    assert calls == ["AC-01", "AC-02"]
    failing[0] = False
    next(w for w in app.sidebar.selectbox if w.label == "Accessibility check").select("AC-01").run()
    app.sidebar.checkbox[0].check().run()
    next(b for b in app.sidebar.button if b.label == "Retry unavailable explanations").click().run()
    assert calls == ["AC-01", "AC-02", "AC-01"]
    states = app.session_state["scan"]["ai_results"]
    assert states["AC-01-1"].status == AIStatus.COMPLETE
    assert states["AC-02-1"].status == AIStatus.UNAVAILABLE
    assert next(b for b in app.sidebar.button if b.label == "Retry unavailable explanations").disabled


def test_sidebar_key_and_model_used_for_requests(monkeypatch):
    from accesscheck.ai import AIConfig
    from accesscheck.ui import MODEL_CHOICES
    monkeypatch.setattr("accesscheck.ai.load_config", lambda secrets=None: AIConfig("server-key"))
    seen = []
    def explain(self, rule, finding):
        seen.append(self.config)
        return explanation(finding)
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", explain)
    monkeypatch.setattr("accesscheck.retrieval.fetch_html", lambda url: RetrievedPage(url, b'<html lang="en"><title>Test</title><img></html>'))
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    assert len(MODEL_CHOICES) == 4
    assert any("AccessCheck AI</h1>" in m.value for m in app.markdown)
    key_input = next(w for w in app.sidebar.text_input if w.label == "Groq API key")
    assert key_input.value == ""
    key_input.set_value("session-test-key").run()
    next(w for w in app.sidebar.selectbox if w.label == "Groq model").select("openai/gpt-oss-120b").run()
    next(w for w in app.text_input if w.label == "Website URL").set_value("https://example.com")
    next(w for w in app.button if w.label == "Analyse Website").click().run()
    assert seen == [AIConfig("session-test-key", "openai/gpt-oss-120b")]
    next(w for w in app.sidebar.selectbox if w.label == "Groq model").select("qwen/qwen3.8-27b").run()
    assert len(seen) == 1
    assert not any("session-test-key" in t.value for t in app.text)
    assert not app.exception


def test_sidebar_blank_key_falls_back_to_server(monkeypatch):
    from accesscheck.ai import AIConfig
    monkeypatch.setattr("accesscheck.ai.load_config", lambda secrets=None: AIConfig("server-key"))
    seen = []
    def explain(self, rule, finding):
        seen.append(self.config.api_key)
        return explanation(finding)
    monkeypatch.setattr("accesscheck.ai.GroqAssistant.explain", explain)
    app = launch(monkeypatch, '<html lang="en"><title>Test</title><img></html>')
    assert seen == ["server-key"]
    assert not app.exception
