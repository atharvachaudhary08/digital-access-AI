"""Run with: streamlit run app.py"""
import logging
from uuid import uuid4

import streamlit as st

from accesscheck import analyze_html
from accesscheck.formatting import format_analysis
from accesscheck.retrieval import RetrievalError, fetch_html, validate_url
from accesscheck.ai import AIResult, GroqAssistant, finding_pairs, process_next
from accesscheck.report import render_report
from accesscheck.ui import render_header, render_ai_settings


def main():
    st.set_page_config(page_title="AccessCheck AI", page_icon="🔎", layout="wide")
    render_header()
    config = render_ai_settings()
    st.caption("Checks use retrieved HTML. JavaScript-rendered content and login-protected pages are not supported.")
    with st.form("analyse"):
        url = st.text_input("Website URL", placeholder="https://example.com")
        submitted = st.form_submit_button("Analyse Website")
    if submitted:
        st.session_state.pop("result_text", None)
        st.session_state.pop("scan", None)
        progress = st.empty()
        try:
            progress.info("Validating URL…")
            normalized = validate_url(url)
            progress.info("Retrieving public webpage…")
            page = fetch_html(normalized)
            progress.info("Running 16 accessibility checks…")
            analysis = analyze_html(page.html, page.url)
            output = format_analysis(analysis, normalized)
            print(output, flush=True)
            st.session_state["result_text"] = output
            st.session_state["scan"] = {
                "id": uuid4().hex, "analysis": analysis, "submitted_url": normalized, "text": output,
                "ai_results": {f.finding_id: AIResult() for _, f in finding_pairs(analysis)},
            }
            progress.empty()
        except RetrievalError as exc:
            progress.empty()
            st.error(str(exc))
            print(f"Analysis error: {exc}", flush=True)
        except Exception:
            logging.exception("Analysis failed")
            progress.empty()
            st.error("Analysis could not finish. Check the server logs for details.")
    if "scan" in st.session_state:
        scan = st.session_state["scan"]
        render_report(scan)
        retry_notice = st.empty()
        assistant = GroqAssistant(config, on_retry=retry_notice.info)
        if process_next(scan["analysis"], scan["ai_results"], assistant):
            st.rerun()


if __name__ == "__main__":
    main()
