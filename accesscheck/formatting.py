from collections import Counter

from .models import Analysis, Status


def format_analysis(analysis: Analysis, submitted_url: str | None = None) -> str:
    counts = Counter(result.status for result in analysis.results)
    failures = sum(not f.requires_verification for r in analysis.results for f in r.findings)
    verification = sum(f.requires_verification for r in analysis.results for f in r.findings)
    lines = [f"Submitted URL: {submitted_url or analysis.url}", f"Analysed URL: {analysis.url}",
             "Analysis: " + ("INCOMPLETE" if any(r.error for r in analysis.results) else "COMPLETE"),
             f"HTML elements parsed: {analysis.element_count}",
             "", "Summary",
             "Checks: " + " | ".join(f"{status}: {counts[status]}" for status in Status),
             f"Findings: {failures} definite failures | {verification} require verification (may overlap on the same element)",
             "PASS means no issue was found by the implemented static check; it does not certify accessibility.",
             "Identifiers: tag#id uses a unique ID; tag[n] is the nth tag of that type in the parsed page, not a CSS selector.",
             "", "Details"]
    for result in analysis.results:
        failed = sum(not f.requires_verification for f in result.findings)
        verify = sum(f.requires_verification for f in result.findings)
        lines.append(f"{result.rule_id} {result.name}: {result.status}")
        lines.append(f"  Evaluated: {result.evaluated_count}; failures: {failed}; requires verification: {verify}")
        if result.excluded_count:
            lines.append(f"  Excluded from header checks: {result.excluded_count} layout candidates (not counted as PASS)")
        lines.extend(f"  Note: {note}" for note in result.notes)
        if result.error:
            lines.append(f"  ERROR — {result.error}")
        for finding in result.findings:
            snippet = " ".join(finding.html.split())
            lines.extend([f"  {finding.status} — {finding.location}: {finding.reason}",
                          f"  {snippet[:300]}{'…' if len(snippet) > 300 else ''}"])
        lines.append("")
    lines.append("Coverage notes:")
    lines.extend(f"  - {note}" for note in analysis.coverage_notes)
    return "\n".join(lines)
