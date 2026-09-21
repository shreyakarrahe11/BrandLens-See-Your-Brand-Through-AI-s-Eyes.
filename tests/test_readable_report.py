"""Reader guidance must stay faithful to the measured audit evidence."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shared.readable_report import enrich_report, explain_finding


def test_explanations_preserve_evidence_and_do_not_depend_on_finding_number():
    finding = dict(id='FRESH-099', title="Conflicting values found for 'price' across pages",
        evidence='Price is 10 on /a and 20 on /b', severity='high', confidence=0.8,
        suggested_action={'summary': 'Review prices', 'priority': 'high'})
    original = deepcopy(finding)
    result = enrich_report(dict(findings=[finding], audit_metadata={'pages_analyzed': 2}))
    assert finding == original
    for key, value in original.items():
        assert result['findings'][0][key] == value
    guide = result['findings'][0]['explanation']
    assert guide['title'] == 'Different pages give different answers'
    assert 'not decided which version is correct' in guide['meaning']
    assert guide['owner'] and guide['steps'] and guide['verification']


def test_unreadable_site_does_not_claim_a_clean_bill_of_health():
    data = enrich_report(dict(findings=[], overall_score=100, audit_metadata={'pages_analyzed': 0}))
    assert data['reader_summary']['assessed'] is False
    assert 'could not assess' in data['reader_summary']['headline']
    assert data['overall_score'] == 100  # Canonical score preserved; presentation explains its limitation.


def test_unknown_pattern_is_not_explained_as_a_different_problem():
    finding = dict(id='DISC-001', title='A new kind of check', evidence='Example observation', severity='low', suggested_action={})
    guide = explain_finding(finding)
    assert guide['title'] == finding['title']
    assert 'structured data' not in guide['meaning']


def test_empty_success_and_incomplete_coverage_are_explained():
    data = enrich_report(dict(findings=[], audit_metadata={'pages_analyzed': 3, 'pages_rendered': 0}))
    assert data['reader_summary']['assessed'] is True
    assert 'cannot prove' in data['reader_summary']['meaning']
    assert 'was not assessed' in data['reader_summary']['rendering_note']


def test_html_export_escapes_untrusted_evidence_and_explains_actions():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/audit-orchestrator/scripts'))
    from html_report import render_html_report
    f = dict(id='CUSTOM-1', title='<script>bad()</script>', severity='low',
             evidence='<img src=x onerror=bad()>', suggested_action={'summary': 'Review text', 'priority': 'low'})
    rendered = render_html_report(dict(site='https://example.test', audited_at='2026-09-11',
        findings=[f], priority_order=['CUSTOM-1'], overall_score=99, audit_metadata={'pages_analyzed':1}))
    assert '<script>bad()' not in rendered
    assert '<img src=x' not in rendered
    assert '&lt;script&gt;' in rendered
    assert 'What to do' in rendered and 'How to know it worked' in rendered
