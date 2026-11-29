import pytest

from accesscheck import analyze_html
from accesscheck.formatting import format_analysis
from accesscheck.html import Document
from accesscheck.models import Status


def tables(html):
    return analyze_html(html, "fixture").results[9]


@pytest.mark.parametrize("html", [
    '<table><tr><td>Article <a href="/">Read more</a></td></tr></table>',
    '<table width="800" cellpadding="0"><tr><td><img width="1" height="30" src="spacer.gif"></td><td>Navigation</td></tr></table>',
    '<table width="800" cellspacing="0"><tr><td><table role="table"><tr><th>Header</th></tr></table></td></tr></table>',
    '<table role="presentation"><tr><td>X</td><td>Y</td></tr></table>',
])
def test_layout_exclusions_are_visible_not_passes(html):
    result = tables(html)
    assert not result.findings
    assert result.excluded_count == 1
    assert result.notes[0].startswith("Excluded table[1]")
    if result.evaluated_count == 0:
        assert result.status == Status.NA


@pytest.mark.parametrize("attributes", ['border="0"', 'width="800" cellpadding="0" cellspacing="0"', ''])
def test_presentation_attributes_alone_do_not_hide_headerless_data(attributes):
    result = tables(f'<table {attributes}><tr><td>Item</td><td>Price</td></tr><tr><td>Book</td><td>12</td></tr></table>')
    assert result.status == Status.VERIFY
    assert result.excluded_count == 0
    assert "insufficient evidence" in result.findings[0].reason


@pytest.mark.parametrize("markup", ['<caption>Prices</caption>', '<thead><tr><td>Prices</td></tr></thead>'])
def test_data_markup_overrides_layout_hints(markup):
    result = tables(f'<table width="800" cellpadding="0">{markup}<tr><td><img width="1"></td><td>12</td></tr></table>')
    assert result.status == Status.VERIFY
    assert result.excluded_count == 0


@pytest.mark.parametrize("attribute", ['aria-label="Price"', 'summary="Price"', 'aria-labelledby="title"'])
def test_named_single_cell_table_is_not_silently_excluded(attribute):
    assert tables(f'<table {attribute}><tr><td>12</td></tr></table>').status == Status.VERIFY


def test_declared_data_table_always_checked_even_with_layout_hints():
    result = tables('<table role="table" width="800" cellpadding="0"><tr><td><img width="1"></td></tr></table>')
    assert result.status == Status.FAIL
    assert not result.excluded_count


def test_inner_data_table_remains_checked_inside_layout_wrapper():
    result = tables('<table><tr><td><table role="table"><tr><td>Missing header</td></tr></table></td></tr></table>')
    assert result.excluded_count == 1
    assert result.evaluated_count == 1
    assert result.status == Status.FAIL
    assert result.findings[0].location == "table[2]"


def test_short_identifiers_are_unique_even_with_duplicate_ids_and_identical_tags():
    doc = Document('<main><img id="logo"><img id="duplicate"><img id="duplicate"><img><img><img id="odd:id"></main>')
    images = doc.soup.find_all("img")
    identifiers = [doc.location(e) for e in images]
    assert identifiers == ["img#logo", "img[2]", "img[3]", "img[4]", "img[5]", "img[6]"]
    assert len(set(identifiers)) == len(images)
    assert doc.location(doc.soup) == "document"


def test_full_locator_preserved_on_finding():
    result = analyze_html('<html><body><div><img></div></body></html>', "fixture")
    finding = result.results[0].findings[0]
    assert finding.location == "img[1]"
    assert finding.full_location == 'html:nth-of-type(1) > body:nth-of-type(1) > div:nth-of-type(1) > img:nth-of-type(1)'
    assert finding.full_location not in format_analysis(result)


def test_summary_counts_rules_separately_from_findings_and_mixed_status():
    analysis = analyze_html('<html lang="en"><title>Test</title><img><img><table role="table"><tr><td>X</td></tr></table><table><tr><td>A</td><td>B</td></tr></table></html>', "fixture")
    output = format_analysis(analysis)
    assert "Checks: PASS: 3 | FAIL: 2 | REQUIRES VERIFICATION: 0 | NOT APPLICABLE: 11 | ERROR: 0" in output
    assert "Findings: 3 definite failures | 1 require verification" in output
    assert output.index("Summary") < output.index("Details") < output.index("AC-01")


def test_summary_handles_errors_and_layout_only_result():
    analysis = analyze_html('<html lang="en"><title>Test</title><table><tr><td>Content</td></tr></table></html>', "fixture")
    analysis.results[0].error = "Test error"
    output = format_analysis(analysis)
    assert "Analysis: INCOMPLETE" in output
    assert "ERROR: 1" in output
    assert "Excluded from header checks: 1 layout candidates (not counted as PASS)" in output
