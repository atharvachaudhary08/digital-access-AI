"""Application styling and session-only AI settings."""
import streamlit as st
from html import escape

from .ai import AIConfig, DEFAULT_MODEL

# Groq's documented strict JSON-schema models, checked 2026-11-26.
MODEL_CHOICES = {
    "openai/gpt-oss-20b": "GPT-OSS 20B",
    "openai/gpt-oss-120b": "GPT-OSS 120B",
    "qwen/qwen3.8-27b": "Qwen 3.8 27B",
    "meta-models/muse-spark-open": "Muse Spark Open",
}


def render_header():
    st.markdown("""<style>
    .st-key-accesscheck_hero {text-align:center; padding:1.3rem 0 1.6rem;}
    .st-key-accesscheck_hero h1 {font-size:clamp(2.1rem,5vw,3.2rem); font-weight:800;
      letter-spacing:-0.04em; margin:0; padding-bottom:.6rem;}
    .st-key-accesscheck_hero p {margin:0; color:var(--text-color); opacity:.75; font-size:1.05rem;}
    [class*="st-key-kpi_"] {border-radius:16px; padding:1.2rem;
      background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.2);}
    .st-key-kpi_findings {border-top:4px solid #6366f1;}
    .st-key-kpi_failures {border-top:4px solid #e85d75;}
    .st-key-kpi_verification {border-top:4px solid #dba526;}
    [class*="st-key-kpi_"] [data-testid="stMetricValue"] {font-size:2.6rem; font-weight:750;}
    .st-key-report_secondary [data-testid="stExpander"] summary {
      color:var(--text-color); opacity:.65; background:rgba(128,128,128,.08);}
    [class*="st-key-ai_panel_"] {border-radius:14px; padding:1rem 1.2rem;
      border:1px solid rgba(139,92,246,.4); border-left:5px solid #8b5cf6;
      background:linear-gradient(135deg,rgba(139,92,246,.10),rgba(14,165,233,.08));}
    [class*="st-key-ai_section_"] {border-left:4px solid #06b6d4; padding-left:1rem; margin:.5rem 0;}
    [class*="st-key-ai_section_solution"] {border-color:#10b981;}
    [class*="st-key-ai_section_impact"] {border-color:#f59e0b;}
    [class*="st-key-ai_section_users"] {border-color:#ec4899;}
    [class*="st-key-ai_section_improvement"] {border-color:#8b5cf6;}
    .ac-urls {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1rem; margin:.4rem 0 1.3rem;}
    .ac-url-card {padding:1rem 1.2rem; border:1px solid rgba(128,128,128,.25);
      border-radius:14px; background:var(--secondary-background-color); border-top:3px solid #6366f1;}
    .ac-url-card:last-child {border-top-color:#06b6d4;}
    .ac-url-label {font-size:.78rem; font-weight:750; letter-spacing:.06em; text-transform:uppercase; margin-bottom:.5rem;}
    .ac-url-value {font-size:.95rem; line-height:1.6; overflow-wrap:anywhere;}
    .ac-table-wrap {overflow-x:auto; border:1px solid rgba(128,128,128,.25); border-radius:14px; margin:1rem 0 1.5rem;}
    .ac-table {width:100%; border-collapse:collapse; font-size:.9rem;}
    .ac-table caption {text-align:left; padding:1rem 1.2rem; font-size:1.05rem; font-weight:750; caption-side:top;}
    .ac-table thead {background:rgba(99,102,241,.12);}
    .ac-table th,.ac-table td {padding:.85rem 1rem; text-align:left; border-bottom:1px solid rgba(128,128,128,.15);}
    .ac-table thead th {font-size:.78rem; letter-spacing:.03em; white-space:nowrap;}
    .ac-table tbody th {font-weight:500; min-width:230px;}
    .ac-table tbody tr:nth-child(even) {background:rgba(128,128,128,.045);}
    .ac-table tbody tr:hover {background:rgba(99,102,241,.08);}
    .ac-table tbody tr:last-child>* {border-bottom:0;}
    .ac-table .ac-number {text-align:right; font-variant-numeric:tabular-nums;}
    .ac-rule-id {font-weight:750; white-space:nowrap; margin-right:.5rem;}
    .ac-status {display:inline-block; border-radius:999px; padding:.3rem .65rem; font-size:.72rem; font-weight:750; white-space:nowrap;}
    .ac-pass {background:#dcfce7; color:#166534;}
    .ac-fail,.ac-error {background:#ffe4e6; color:#9f1239;}
    .ac-verify {background:#fef3c7; color:#854d0e;}
    .ac-na {background:#e2e8f0; color:#334155;}
    @media(max-width:640px) {.ac-urls {grid-template-columns:1fr;}}
    </style>""", unsafe_allow_html=True)
    with st.container(key="accesscheck_hero"):
        st.title("AccessCheck AI")
        st.write("Clear accessibility findings. Practical AI guidance.")


def render_ai_settings() -> AIConfig:
    with st.sidebar:
        st.header("AI settings")
        key = st.text_input("Groq API key", type="password", key="groq_session_key",
                            help="Used only in this browser session. Never saved to disk.")
        if "groq_session_model" not in st.session_state:
            st.session_state["groq_session_model"] = DEFAULT_MODEL
        model = st.selectbox("Groq model", list(MODEL_CHOICES), key="groq_session_model",
                             format_func=lambda item: f"{MODEL_CHOICES[item]} · {item}")
        st.caption("Settings apply to upcoming requests and retries. Completed explanations are retained.")
        if key.strip():
            st.caption("Using your session key. It is not saved to disk.")
        else:
            st.caption("Enter a Groq key to enable AI explanations.")
    return AIConfig(key.strip(), model)


def render_urls(submitted_url, analysed_url):
    cards = "".join(
        f'<div class="ac-url-card"><div class="ac-url-label">{label}</div>'
        f'<div class="ac-url-value">{escape(url)}</div></div>'
        for label, url in [("Submitted URL", submitted_url), ("Analysed URL", analysed_url)]
    )
    st.html(f'<div class="ac-urls">{cards}</div>')


def render_checks_table(results):
    classes = {"PASS": "pass", "FAIL": "fail", "ERROR": "error",
               "REQUIRES VERIFICATION": "verify", "NOT APPLICABLE": "na"}
    rows = []
    for result in results:
        status = str(result.status)
        counts = [result.evaluated_count,
                  sum(not f.requires_verification for f in result.findings),
                  sum(f.requires_verification for f in result.findings), result.excluded_count]
        cells = "".join(f'<td class="ac-number">{int(count)}</td>' for count in counts)
        rows.append(f'<tr><th scope="row"><span class="ac-rule-id">{escape(result.rule_id)}</span>'
                    f'{escape(result.name)}</th><td><span class="ac-status ac-{classes[status]}">{escape(status)}</span></td>{cells}</tr>')
    headers = '<th scope="col">Accessibility check</th><th scope="col">Status</th>'
    headers += "".join(f'<th scope="col" class="ac-number">{label}</th>'
                       for label in ["Evaluated", "Failures", "Verification", "Excluded"])
    st.html('<div class="ac-table-wrap" tabindex="0" role="region" aria-label="Accessibility check results">'
            '<table class="ac-table"><caption>Check overview</caption>'
            f'<thead><tr>{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
