from pathlib import Path

import pytest

from accesscheck import analyze_html
from accesscheck.formatting import format_analysis
from accesscheck.models import Status

FIXTURES = Path(__file__).parent / "fixtures"


def rule(number, html):
    result = analyze_html(html, "https://example.com").results[number - 1]
    assert result.error is None
    return result


def test_all_sixteen_pass_fixture():
    analysis = analyze_html((FIXTURES / "accessible.html").read_bytes(), "fixture")
    assert len(analysis.results) == 16
    assert all(r.status == Status.PASS for r in analysis.results)
    assert not any(r.findings for r in analysis.results)


def test_demo_has_all_expected_failures_and_only_specific_verifications():
    analysis = analyze_html((FIXTURES / "demo.html").read_bytes(), "fixture")
    assert all(r.status in {Status.FAIL, Status.VERIFY} for r in analysis.results)
    assert {r.rule_id for r in analysis.results if any(f.requires_verification for f in r.findings)} == {
        "AC-05", "AC-08", "AC-10", "AC-16"}
    assert analysis.results[9].status == Status.FAIL
    assert len(analysis.results[15].findings) == 1  # No duplicate radio-group warning.


@pytest.mark.parametrize("number,html", [
    (1, '<img src="x">'), (2, '<button><i aria-hidden="true">Search</i></button>'),
    (3, '<input placeholder="Name">'), (4, '<a href="/x"></a>'),
    (6, '<title> </title>'), (7, '<html lang=" "></html>'),
    (9, '<iframe src="/x"></iframe>'), (10, '<table role="table"><tr><td>X</td></tr></table>'),
    (11, '<p id="x"></p><p id="x"></p>'), (12, '<button aria-pressed="maybe">Go</button>'),
    (13, '<button aria-labelledby="missing"></button>'), (14, '<a tabindex="+2">Go</a>'),
    (15, '<input type="image" src="go.png">'),
])
def test_definite_failure(number, html):
    result = rule(number, html)
    assert result.status == Status.FAIL
    assert all(not f.requires_verification for f in result.findings)
    assert all(f.html and f.location for f in result.findings)


@pytest.mark.parametrize("number,html", [
    (5, '<h2>Title</h2><h4>Subsection</h4>'),
    (8, '<video muted src="silent.mp4"></video>'),
    (8, '<video><track kind="subtitles" src="x.vtt"></video>'),
    (8, '<video><track kind="captions" src=""></video>'),
    (10, '<table><tr><td>X</td><td>Y</td></tr></table>'),
    (16, '<fieldset><input aria-label="Name"></fieldset>'),
    (16, '<input type="radio" name="x"><input type="radio" name="x">'),
])
def test_specific_verification(number, html):
    assert rule(number, html).status == Status.VERIFY


@pytest.mark.parametrize("number,html", [
    (1, '<img alt="">'), (1, '<img alt="potentially poor but present">'),
    (2, '<button aria-label="Search"><i></i></button>'),
    (2, '<button aria-labelledby="label" aria-label=""><i></i></button><span id="label" hidden>Search</span>'),
    (2, '<button aria-labelledby="missing" aria-label="Fallback"></button>'),
    (2, '<button><img alt="Search"></button>'),
    (2, '<input type="submit"><input type="reset">'),
    (3, '<label for="name">Name</label><input id="name">'),
    (3, '<label>Name<input></label>'), (3, '<select aria-label="Country"></select>'),
    (4, '<a href="/" title="Home"></a>'),
    (5, '<h2>Start</h2><h3>Child</h3><h1>Return</h1><h1>Another</h1>'),
    (6, '<title>Page</title>'), (7, '<html lang="en"></html>'),
    (8, '<video><track kind="captions" src="x.vtt"></video>'),
    (9, '<iframe aria-label="Weather"></iframe>'),
    (10, '<table><tr><th>Item</th></tr></table>'),
    (11, '<p id="one"></p><p id="two"></p>'),
    (12, '<div role="future-role button" aria-pressed="mixed">Toggle</div>'),
    (12, '<input type="checkbox" aria-checked="true">'),
    (12, '<div role="slider" aria-valuenow="1.5" aria-valuemin="0" aria-valuemax="2"></div>'),
    (12, '<div aria-relevant="additions text"></div>'),
    (13, '<div aria-describedby="a b"></div><p id="a"></p><p id="b"></p>'),
    (14, '<button tabindex="0">Go</button><div tabindex="-1"></div>'),
    (15, '<input type="image" aria-label="Send">'),
    (16, '<fieldset><legend>Details</legend><input aria-label="Name"></fieldset>'),
    (16, '<div role="radiogroup" aria-label="Delivery"><input type="radio" name="x"><input type="radio" name="x"></div>'),
])
def test_no_false_verification_or_failure(number, html):
    assert rule(number, html).status == Status.PASS


@pytest.mark.parametrize("number,html", [
    (1, '<img hidden>'), (2, '<div aria-hidden="true"><button></button></div>'),
    (3, '<input type="hidden"><input type="submit"><input type="image" alt="Go">'),
    (4, '<a id="anchor"></a>'), (10, '<table role="presentation"><tr><td>Layout</td></tr></table>'),
    (16, '<fieldset></fieldset>'), (16, '<input type="radio" name="one">'),
    (16, '<form><input type="radio" name="x"></form><form><input type="radio" name="x"></form>'),
])
def test_not_applicable(number, html):
    assert rule(number, html).status == Status.NA


@pytest.mark.parametrize("html", [
    '<div role="made-up"></div>', '<div role="widget"></div>',
    '<button aria-cheked="true">Go</button>', '<button aria-checked="true">Go</button>',
    '<div role="radio" aria-checked="mixed"></div>', '<div role="generic" aria-label="X"></div>',
    '<div role="heading" aria-level="0">X</div>', '<div role="slider" aria-valuenow="NaN"></div>',
    '<div aria-live="loud"></div>', '<div aria-details="one two"></div>',
])
def test_aria_invalid(html):
    assert rule(12, html).status == Status.FAIL


def test_name_precedence_empty_valid_reference_does_not_fall_back():
    assert rule(2, '<button aria-labelledby="label" aria-label="Fallback">Text</button><span id="label"></span>').status == Status.FAIL


def test_hidden_text_and_comments_do_not_name_button():
    assert rule(2, '<button><!-- label --><span hidden>Hidden</span></button>').status == Status.FAIL


def test_nested_table_headers_do_not_label_outer_table():
    result = rule(10, '<table role="table"><tr><td><table><tr><th>Inner</th></tr></table></td></tr></table>')
    assert result.status == Status.FAIL
    assert len(result.findings) == 1


def test_unknown_coverage_is_explicit_not_verification():
    analysis = analyze_html('<div role="doc-abstract" aria-description="Details"></div>', "fixture")
    assert any("not validated" in note for note in analysis.coverage_notes)
    assert not analysis.results[11].findings


def test_rule_exception_cannot_become_pass(monkeypatch):
    import accesscheck.analysis as module
    original = module.run_rule
    def broken(number, *args):
        if number == 2:
            raise RuntimeError("test fault")
        return original(number, *args)
    monkeypatch.setattr(module, "run_rule", broken)
    analysis = analyze_html('<html lang="en"><title>Test</title></html>', "fixture")
    assert analysis.results[1].status == Status.ERROR
    assert analysis.results[5].status == Status.PASS
    assert "Analysis: INCOMPLETE" in format_analysis(analysis)


def test_output_includes_all_checks_and_separate_mixed_counts():
    analysis = analyze_html((FIXTURES / "demo.html").read_text(), "https://example.com/final")
    output = format_analysis(analysis, "https://example.com/start")
    for i in range(1, 17):
        assert f"AC-{i:02}" in output
    assert "failures: 1; requires verification: 1" in output
    assert "https://example.com/start" in output
    assert "https://example.com/final" in output
