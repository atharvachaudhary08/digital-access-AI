"""Streamlit report rendering. Scanned and generated content is never executed."""
import math

import streamlit as st

from .ai import AIResult, AIStatus, finding_pairs, overall_status
from .ui import render_urls, render_checks_table


def retry_candidates(analysis, results, selected):
    return [f.finding_id for _, f in filter_findings(analysis, selected)
            if results[f.finding_id].status == AIStatus.UNAVAILABLE]


def render_filters(scan):
    analysis, results = scan["analysis"], scan["ai_results"]
    with st.sidebar:
        st.divider()
        st.header("Report filters")
        selected = st.selectbox("Accessibility check", ["All checks"] + [r.rule_id for r in analysis.results],
                               format_func=lambda key: key if key == "All checks" else next(f"{r.rule_id} {r.name}" for r in analysis.results if r.rule_id == key),
                               key=f"filter_{scan['id']}")
        only_verification = st.checkbox("Requires verification only", key=f"verify_{scan['id']}")
        candidates = retry_candidates(analysis, results, selected)
        st.caption(f"{len(candidates)} unavailable explanations in {selected.lower() if selected == 'All checks' else selected}.")
        st.caption("Retry uses the selected check, across all pages, regardless of the verification filter.")
        if st.button("Retry unavailable explanations", key=f"retry_{scan['id']}", disabled=not candidates):
            for key in candidates:
                results[key] = AIResult()
            st.rerun()
    return selected, only_verification


def filter_findings(analysis, rule_id="All checks", verification_only=False):
    return [(r, f) for r, f in finding_pairs(analysis)
            if (rule_id == "All checks" or rule_id == r.rule_id)
            and (not verification_only or f.requires_verification)]


def render_finding(rule, finding, state):
    with st.expander(f"{rule.rule_id} {rule.name} — {finding.status} — {finding.location}"):
        st.text(f"Element: {finding.tag} | Identifier: {finding.location}")
        st.text(f"Rule finding: {finding.reason}")
        st.text(f"Requires verification: {'Yes' if finding.requires_verification else 'No'}")
        if finding.guideline:
            st.text(f"Guideline: {finding.guideline}")
        st.caption("Original HTML")
        st.code(finding.html, language="html")
        st.caption("Surrounding context")
        st.text(finding.context or "No surrounding text available.")
        if state.status == AIStatus.PENDING:
            st.info("AI explanation pending.")
            return
        if state.status == AIStatus.UNAVAILABLE:
            st.warning(state.error or "AI explanation unavailable.")
            return
        explanation = state.explanation
        with st.container(key=f"ai_panel_{finding.finding_id}"):
            st.markdown("### ✨ AI explanation")
            st.caption("AI-generated suggestions — review before using")
            for key, label, text in [
                ("problem", "🔎 What is the problem?", explanation.explanation),
                ("users", "👥 Who is affected?", "; ".join(explanation.affected_users)),
                ("impact", "💡 Real-world impact", explanation.impact_example),
                ("solution", "🛠 Recommended solution", explanation.recommendation),
                ("improvement", "✨ How the correction helps", explanation.improvement),
            ]:
                with st.container(key=f"ai_section_{key}_{finding.finding_id}"):
                    st.markdown(f"**{label}**")
                    st.text(text)
            if explanation.corrected_html is not None:
                st.markdown("**💻 Suggested corrected HTML**")
                st.caption("Use the code block's copy control")
                st.code(explanation.corrected_html, language="html")
            else:
                st.info(f"Correction withheld: {explanation.code_withheld_reason}")
            if finding.requires_verification:
                st.markdown("**🔍 What to verify**")
                st.text(explanation.manual_check)


def render_report(scan):
    analysis, results = scan["analysis"], scan["ai_results"]
    pairs = finding_pairs(analysis)
    failed = sum(not f.requires_verification for _, f in pairs)
    verification = len(pairs) - failed
    st.subheader("Accessibility report")
    render_urls(scan["submitted_url"], analysis.url)
    if any(r.error for r in analysis.results):
        st.warning("Rule analysis incomplete: a checker could not finish.")
    else:
        st.success("Analysis complete.")
    completed = sum(item.status == AIStatus.COMPLETE for item in results.values())
    st.text(f"AI explanations: {overall_status(results)} — {completed}/{len(results)} complete")
    if results and overall_status(results) == "processing":
        st.progress(completed / len(results), text="Generating explanations; rule findings are available below.")
    if not results:
        st.info("No findings require AI explanations.")
    errors = sorted({item.error for item in results.values() if item.error})
    for message in errors:
        st.warning(message)
    columns = st.columns(3)
    for column, key, label, count, description in [
        (columns[0], "findings", "Rule-based findings", len(pairs), "All detected findings"),
        (columns[1], "failures", "Definite failures", failed, "Confirmed rule failures"),
        (columns[2], "verification", "Require verification", verification, "Specific cases for human review"),
    ]:
        with column:
            with st.container(key=f"kpi_{key}"):
                st.metric(label, count)
                st.caption(description)
    st.text(f"HTML elements parsed: {analysis.element_count} | Unique elements evaluated: {analysis.evaluated_element_count} | Document-level checks: {analysis.document_check_count}")
    st.caption("Findings may overlap on the same element. PASS means no issue found by this check, not accessibility certification.")
    render_checks_table(analysis.results)
    selected, only_verification = render_filters(scan)
    visible = filter_findings(analysis, selected, only_verification)
    st.caption(f"Showing {len(visible)} of {len(pairs)} findings matching filters.")
    if not visible:
        st.info("No findings match the selected filters.")
    else:
        pages = math.ceil(len(visible) / 20)
        page = st.selectbox("Page", list(range(1, pages + 1)), key=f"page_{scan['id']}_{selected}_{only_verification}")
        for rule, finding in visible[(page - 1) * 20:page * 20]:
            render_finding(rule, finding, results[finding.finding_id])
    with st.container(key="report_secondary"):
        with st.expander("Layout exclusions and coverage limitations"):
            for rule in analysis.results:
                if rule.error:
                    st.text(f"{rule.rule_id}: {rule.error}")
                for note in rule.notes:
                    st.text(f"{rule.rule_id}: {note}")
            for note in analysis.coverage_notes:
                st.text(note)
            st.text("AI explanations can be incorrect. Suggestions do not change rule outcomes or verification flags.")
        with st.expander("Plain-text results"):
            st.code(scan["text"], language=None)
